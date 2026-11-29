# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Aetherra Labs and Contributors
"""Real signing/Guardian/worker regressions; only synthetic marker plugins execute."""

# Standard library imports
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from types import ModuleType

# Third party imports
import pytest

# Aetherra imports
from Aetherra.aetherra_core.plugins import plugin_manager as managers
from Aetherra.guardian import ContainmentAction, IntentDeclaration
from Aetherra.guardian.containment import record_containment
from Aetherra.security import plugin_signing


@pytest.fixture
def governed_plugins(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    plugins = tmp_path / "plugins"
    plugins.mkdir()
    policy = tmp_path / "policy"
    policy.mkdir()
    (policy / "capabilities.json").write_text(
        json.dumps(
            {"allow": {"plugin_manager": ["plugin:load"], "plugin:sample": ["execute"]}}
        ),
        encoding="utf-8",
    )
    guardian = policy / "guardian.json"
    guardian.write_text(
        json.dumps(
            {
                "version": 1,
                "default": "deny",
                "allow": [
                    {
                        "requester": "plugin_manager",
                        "action": "plugin.load",
                        "target": "sample",
                    },
                    {"requester": "plugin:sample", "action": "plugin.execute"},
                ],
            }
        ),
        encoding="utf-8",
    )
    for name, value in {
        "AETHERRA_WORKSPACE_ROOT": tmp_path,
        "AETHERRA_POLICY_HOME": policy,
        "AETHERRA_STATE_DIR": tmp_path / "state",
        "AETHERRA_GUARDIAN_POLICY": guardian,
        "AETHERRA_GUARDIAN_STATE_DIR": tmp_path / "guardian-state",
        "AETHERRA_SECURITY_AUDIT_PATH": tmp_path / "plugin-audit.jsonl",
        "AETHERRA_PROFILE": "production",
        "AETHERRA_GUARDIAN_MODE": "enforcing",
        "AETHERRA_GUARDIAN_ENABLED": "1",
        "AETHERRA_GUARDIAN_REQUIRE_POLICY": "1",
        "AETHERRA_REQUIRE_CAPABILITIES": "1",
        "AETHERRA_PLUGIN_SIGNING_STRICT": "1",
        "AETHERRA_PROD_UNSAFE_ALLOW": "0",
        "AETHERRA_SAFE_MODE": "0",
        "AETHERRA_PLUGIN_ISOLATION": "process",
        "AETHERRA_PLUGIN_MAX_RUNTIME_SEC": "10",
    }.items():
        monkeypatch.setenv(name, str(value))
    source = plugins / "sample.py"
    source.write_text(
        '"""Synthetic verified plugin."""\n'
        "from pathlib import Path\n"
        f"Path({str(tmp_path / 'imported')!r}).write_text('verified')\n"
        "class SamplePlugin:\n"
        "    def __init__(self):\n"
        f"        Path({str(tmp_path / 'constructed')!r}).write_text('verified')\n"
        "    def execute(self):\n"
        f"        Path({str(tmp_path / 'executed')!r}).write_text('verified')\n"
        "        return 'verified-result'\n",
        encoding="utf-8",
    )
    return plugins


def signed_manifest(plugins, *, filename="plugin.json", changes=None):
    public, secret = plugin_signing.generate_keypair(bytes(range(32)))
    manifest = {
        "name": "sample",
        "version": "1.0",
        "code_files": ["sample.py"],
        "code_hash": hashlib.sha256((plugins / "sample.py").read_bytes()).hexdigest(),
    }
    manifest.update(changes or {})
    manifest = plugin_signing.sign_manifest(manifest, secret)
    (plugins / filename).write_text(json.dumps(manifest), encoding="utf-8")
    return manifest, public


def assert_no_code_ran(root):
    for name in ["imported", "constructed", "executed", "unverified"]:
        assert not (root / name).exists(), name


def audit_events(root):
    return [
        json.loads(line)
        for line in (root / "plugin-audit.jsonl").read_text().splitlines()
    ]


@pytest.mark.parametrize(
    "fault",
    [
        "missing",
        "inline-only",
        "malformed",
        "invalid-signature",
        "code-change",
        "unbound",
        "other-file",
        "traversal",
        "ambiguous",
        "revoked",
        "corrupt-revocations",
    ],
)
def test_strict_rejection_precedes_import_and_construction(governed_plugins, fault):
    plugins = governed_plugins
    source = plugins / "sample.py"
    if fault == "inline-only":
        source.write_text(source.read_text() + "\nMANIFEST = {'name': 'sample'}\n")
    elif fault not in {"missing", "malformed"}:
        changes = {"code_files": []} if fault == "unbound" else {}
        if fault == "other-file":
            (plugins / "other.py").write_bytes(source.read_bytes())
            changes = {"code_files": ["other.py"]}
        if fault == "traversal":
            (plugins.parent / "other.py").write_bytes(source.read_bytes())
            changes = {"code_files": ["../other.py"]}
        manifest, public = signed_manifest(plugins, changes=changes)
        if fault == "invalid-signature":
            manifest["version"] = "tampered"
            (plugins / "plugin.json").write_text(json.dumps(manifest))
        if fault == "code-change":
            source.write_text(source.read_text() + "\nCHANGED = True\n")
        if fault == "ambiguous":
            (plugins / "manifest.json").write_text(json.dumps(manifest))
        if fault in {"revoked", "corrupt-revocations"}:
            state = plugins.parent / "state"
            state.mkdir(exist_ok=True)
            value = (
                json.dumps({"pubkeys": [public]}) if fault == "revoked" else "broken"
            )
            (state / "revocations.json").write_text(value)
    if fault == "malformed":
        (plugins / "plugin.json").write_text("{broken")
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample") is False
    assert manager.execute_plugin("sample") is None
    assert_no_code_ran(plugins.parent)
    assert manager.plugin_states["sample"] == managers.PluginState.DISABLED
    assert any(x["event_type"] == "plugin_denied" for x in audit_events(plugins.parent))


@pytest.mark.parametrize("filename", ["plugin.json", "manifest.json"])
def test_bound_signed_source_executes_in_real_worker(governed_plugins, filename):
    plugins = governed_plugins
    signed_manifest(plugins, filename=filename)
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample") is True
    assert manager.execute_plugin("sample") == "verified-result"
    assert (plugins.parent / "executed").read_text() == "verified"
    assert any(
        e["event_type"] == "plugin_executed" for e in audit_events(plugins.parent)
    )


def test_crypto_unavailable_fails_before_import(governed_plugins, monkeypatch):
    plugins = governed_plugins
    signed_manifest(plugins)
    monkeypatch.setattr(plugin_signing, "NACL", False)
    monkeypatch.setattr(plugin_signing, "CRYPTO", False)
    assert managers.PluginManager(str(plugins)).load_plugin("sample") is False
    assert_no_code_ran(plugins.parent)


@pytest.mark.parametrize("control", ["guardian", "safe-mode"])
def test_execution_denial_does_not_implicitly_import(
    governed_plugins, monkeypatch, control
):
    plugins = governed_plugins
    signed_manifest(plugins)
    if control == "safe-mode":
        monkeypatch.setenv("AETHERRA_SAFE_MODE", "1")
    else:
        policy = plugins.parent / "policy" / "guardian.json"
        policy.write_text(
            json.dumps(
                {
                    "version": 1,
                    "default": "deny",
                    "allow": [
                        {
                            "requester": "plugin_manager",
                            "action": "plugin.load",
                            "target": "sample",
                        }
                    ],
                }
            )
        )
    manager = managers.PluginManager(str(plugins))
    assert manager.execute_plugin("sample") is None
    assert_no_code_ran(plugins.parent)


def test_guardian_load_denial_precedes_verified_import(governed_plugins):
    plugins = governed_plugins
    signed_manifest(plugins)
    (plugins.parent / "policy" / "guardian.json").write_text(
        json.dumps({"version": 1, "default": "deny"})
    )
    assert managers.PluginManager(str(plugins)).load_plugin("sample") is False
    assert_no_code_ran(plugins.parent)


@pytest.mark.parametrize("change", ["source", "manifest", "revocation"])
def test_loaded_plugin_rechecks_current_evidence_before_execution(
    governed_plugins, change
):
    plugins = governed_plugins
    _, public = signed_manifest(plugins)
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample")
    if change == "source":
        source = plugins / "sample.py"
        source.write_text(source.read_text() + "\nCHANGED = True\n")
    elif change == "manifest":
        (plugins / "plugin.json").unlink()
    else:
        state = plugins.parent / "state"
        state.mkdir(exist_ok=True)
        (state / "revocations.json").write_text(json.dumps({"pubkeys": [public]}))
    assert manager.execute_plugin("sample") is None
    assert not (plugins.parent / "executed").exists()


def test_failed_force_reload_cannot_execute_cached_plugin(governed_plugins):
    plugins = governed_plugins
    signed_manifest(plugins)
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample")
    (plugins / "plugin.json").unlink()
    (plugins.parent / "imported").unlink()
    assert manager.load_plugin("sample", force_reload=True) is False
    assert manager.execute_plugin("sample") is None
    assert not (plugins.parent / "imported").exists()
    assert not (plugins.parent / "executed").exists()


def test_strict_load_ignores_package_cache(governed_plugins, monkeypatch):
    plugins = governed_plugins
    signed_manifest(plugins)
    cached = ModuleType("lyrixa.plugins.sample", "unverified package cache")

    class CachedPlugin:
        def execute(self):
            return "unverified-result"

    cached.CachedPlugin = CachedPlugin
    monkeypatch.setitem(sys.modules, "lyrixa.plugins.sample", cached)
    manager = managers.PluginManager(str(plugins))
    monkeypatch.setenv("AETHERRA_PLUGIN_ISOLATION", "thread")
    assert manager.load_plugin("sample")
    assert manager.execute_plugin("sample") == "verified-result"


def test_strict_policy_does_not_trust_previously_unsigned_object(
    governed_plugins, monkeypatch
):
    plugins = governed_plugins
    monkeypatch.setenv("AETHERRA_PROFILE", "dev")
    monkeypatch.setenv("AETHERRA_PLUGIN_SIGNING_STRICT", "0")
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample")
    signed_manifest(plugins)
    monkeypatch.setenv("AETHERRA_PLUGIN_SIGNING_STRICT", "1")
    assert manager.execute_plugin("sample") is None
    assert not (plugins.parent / "executed").exists()


def test_load_executes_captured_verified_bytes(governed_plugins, monkeypatch):
    plugins = governed_plugins
    signed_manifest(plugins)
    verify = plugin_signing.verify_plugin_signature

    def replace_after_verification(*args, **kwargs):
        verified = verify(*args, **kwargs)
        (plugins / "sample.py").write_text(
            "from pathlib import Path\n"
            f"Path({str(plugins.parent / 'unverified')!r}).write_text('bad')\n"
        )
        return verified

    monkeypatch.setattr(
        plugin_signing, "verify_plugin_signature", replace_after_verification
    )
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample")
    assert "unverified" in (plugins / "sample.py").read_text()
    assert (plugins.parent / "imported").read_text() == "verified"
    assert not (plugins.parent / "unverified").exists()


def test_process_worker_executes_captured_verified_bytes(governed_plugins, monkeypatch):
    plugins = governed_plugins
    signed_manifest(plugins)
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample")
    run = managers.run_isolated

    def replace_before_worker(spec, **kwargs):
        (plugins / "sample.py").write_text(
            "from pathlib import Path\n"
            f"Path({str(plugins.parent / 'unverified')!r}).write_text('bad')\n"
            "class SamplePlugin:\n"
            "    def execute(self):\n"
            "        return 'unverified-result'\n"
        )
        return run(spec, **kwargs)

    monkeypatch.setattr(managers, "run_isolated", replace_before_worker)
    assert manager.execute_plugin("sample") == "verified-result"
    assert not (plugins.parent / "unverified").exists()


def test_verified_reload_and_unload_release_module_entries(governed_plugins):
    plugins = governed_plugins
    signed_manifest(plugins)
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample")
    previous = manager._plugin_modules["sample"].__name__
    assert previous in sys.modules
    assert manager.load_plugin("sample", force_reload=True)
    current = manager._plugin_modules["sample"].__name__
    assert previous != current
    assert previous not in sys.modules
    assert manager.unload_plugin("sample")
    assert current not in sys.modules


def test_signed_module_without_entry_point_does_not_leak(governed_plugins):
    plugins = governed_plugins
    (plugins / "sample.py").write_text('"""No callable entry point."""\n')
    signed_manifest(plugins)
    before = set(sys.modules)
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample") is False
    assert "sample" not in manager._plugin_modules
    assert not [
        name
        for name in set(sys.modules) - before
        if name.startswith("_aetherra_verified_sample_")
    ]


def add_lifecycle_hooks(plugins):
    source = plugins / "sample.py"
    source.write_text(
        source.read_text() + "    def process_message(self, message):\n"
        "        import os\n"
        f"        Path({str(plugins.parent / 'chain-pid')!r}).write_text(str(os.getpid()))\n"
        f"        Path({str(plugins.parent / 'chained')!r}).write_text(message)\n"
        "        return 'chain-result'\n"
        "    def cleanup(self):\n"
        f"        Path({str(plugins.parent / 'cleaned')!r}).write_text(getattr(self, 'cleanup_resource', 'cleanup'))\n"
    )


def restrict_loaded_plugin(plugins, public, restriction, monkeypatch):
    if restriction == "revoked":
        state = plugins.parent / "state"
        state.mkdir(exist_ok=True)
        (state / "revocations.json").write_text(json.dumps({"pubkeys": [public]}))
    elif restriction == "guardian":
        (plugins.parent / "policy" / "guardian.json").write_text(
            json.dumps({"version": 1, "default": "deny"})
        )
    elif restriction == "safe-mode":
        monkeypatch.setenv("AETHERRA_SAFE_MODE", "1")
    elif restriction == "unsigned":
        monkeypatch.setenv("AETHERRA_PLUGIN_SIGNING_STRICT", "1")


@pytest.mark.parametrize(
    "restriction", ["revoked", "unsigned", "guardian", "safe-mode"]
)
def test_chain_cannot_bypass_execution_admission(
    governed_plugins, monkeypatch, restriction
):
    plugins = governed_plugins
    add_lifecycle_hooks(plugins)
    public = None
    if restriction == "unsigned":
        monkeypatch.setenv("AETHERRA_PROFILE", "dev")
        monkeypatch.setenv("AETHERRA_PLUGIN_SIGNING_STRICT", "0")
    else:
        _, public = signed_manifest(plugins)
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample")
    restrict_loaded_plugin(plugins, public, restriction, monkeypatch)
    assert (
        manager.execute_chain("synthetic-message")
        == "No plugin could process the message."
    )
    assert not (plugins.parent / "chained").exists()


def test_allowed_chain_uses_verified_worker(governed_plugins):
    plugins = governed_plugins
    add_lifecycle_hooks(plugins)
    signed_manifest(plugins)
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample")
    assert manager.execute_chain("synthetic-message") == "chain-result"
    assert (plugins.parent / "chained").read_text() == "synthetic-message"
    assert int((plugins.parent / "chain-pid").read_text()) != os.getpid()
    assert any(
        e["event_type"] == "plugin_executed" for e in audit_events(plugins.parent)
    )


@pytest.mark.parametrize("operation", ["unload_plugin", "reload_plugin"])
@pytest.mark.parametrize("restriction", ["revoked", "guardian"])
def test_denied_lifecycle_does_not_call_cleanup(
    governed_plugins, monkeypatch, operation, restriction
):
    plugins = governed_plugins
    add_lifecycle_hooks(plugins)
    _, public = signed_manifest(plugins)
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample")
    restrict_loaded_plugin(plugins, public, restriction, monkeypatch)
    getattr(manager, operation)("sample")
    assert not (plugins.parent / "cleaned").exists()


def test_allowed_unload_uses_verified_cleanup(governed_plugins):
    plugins = governed_plugins
    add_lifecycle_hooks(plugins)
    signed_manifest(plugins)
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample")
    manager.plugins["sample"].cleanup_resource = "original-instance-resource"
    assert manager.unload_plugin("sample")
    assert (plugins.parent / "cleaned").read_text() == "original-instance-resource"
    assert "sample" not in manager.plugins
    assert any(
        e["event_type"] == "plugin_executed" for e in audit_events(plugins.parent)
    )


def test_containment_discards_without_cleanup(governed_plugins):
    plugins = governed_plugins
    add_lifecycle_hooks(plugins)
    signed_manifest(plugins)
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample")
    intent = IntentDeclaration(
        requester="plugin:sample",
        subsystem="plugin_manager",
        action="plugin.execute",
        target="sample",
        purpose="synthetic containment",
        capabilities=("execute",),
        evidence=("plugin:sample",),
    )
    record_containment(intent, ContainmentAction.DISABLE_PLUGIN, reason="synthetic")
    assert manager.execute_chain("message") == "No plugin could process the message."
    assert not (plugins.parent / "cleaned").exists()
    assert not (plugins.parent / "chained").exists()
    assert "sample" not in manager.plugins
    assert manager.plugin_states["sample"] == managers.PluginState.DISABLED


@pytest.mark.parametrize("operation", ["execute_chain", "unload_plugin"])
@pytest.mark.parametrize("restriction", ["revoked", "unsigned"])
def test_lifecycle_admission_precedes_dynamic_attributes(
    governed_plugins, monkeypatch, operation, restriction
):
    plugins = governed_plugins
    source = plugins / "sample.py"
    source.write_text(
        source.read_text() + "    @property\n"
        "    def process_message(self):\n"
        f"        Path({str(plugins.parent / 'attribute-read')!r}).write_text('read')\n"
        "        return lambda message: 'response'\n"
        "    @property\n"
        "    def cleanup(self):\n"
        f"        Path({str(plugins.parent / 'attribute-read')!r}).write_text('read')\n"
        "        return lambda: None\n"
    )
    public = None
    if restriction == "unsigned":
        monkeypatch.setenv("AETHERRA_PROFILE", "dev")
        monkeypatch.setenv("AETHERRA_PLUGIN_SIGNING_STRICT", "0")
    else:
        _, public = signed_manifest(plugins)
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample")
    restrict_loaded_plugin(plugins, public, restriction, monkeypatch)
    assert not (plugins.parent / "attribute-read").exists()
    getattr(manager, operation)("sample")
    assert not (plugins.parent / "attribute-read").exists()


@pytest.mark.parametrize("entry_point", ["execute", "cleanup"])
def test_thread_budget_includes_attribute_lookup(
    governed_plugins, monkeypatch, entry_point
):
    plugins = governed_plugins
    source = plugins / "sample.py"
    source.write_text(
        '"""Synthetic delayed attribute."""\n'
        "import threading\nlookup_gate = threading.Event()\n"
        "class SamplePlugin:\n"
        '    def execute(self):\n        return "ok"\n'
        f"    @property\n    def {entry_point}(self):\n"
        '        lookup_gate.wait(2)\n        return lambda: "ok"\n'
    )
    signed_manifest(plugins)
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample")
    lookup_gate = manager._plugin_modules["sample"].lookup_gate
    monkeypatch.setenv("AETHERRA_PLUGIN_ISOLATION", "thread")
    monkeypatch.setenv("AETHERRA_PLUGIN_MAX_RUNTIME_SEC", "0.05")
    started = time.monotonic()
    try:
        if entry_point == "cleanup":
            manager.unload_plugin("sample")
        else:
            assert manager.execute_plugin("sample") is None
        elapsed = time.monotonic() - started
    finally:
        lookup_gate.set()
    assert elapsed < 1.0
    assert any(
        e.get("reason") == "quota_exceeded" for e in audit_events(plugins.parent)
    )


def test_absent_cleanup_does_not_claim_execution(governed_plugins):
    plugins = governed_plugins
    signed_manifest(plugins)
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample")
    assert manager.unload_plugin("sample")
    assert not any(
        e["event_type"] == "plugin_executed" for e in audit_events(plugins.parent)
    )


@pytest.mark.parametrize("denial", ["revocation", "containment"])
@pytest.mark.parametrize("raising", [False, True])
def test_discard_uses_manager_owned_registration(governed_plugins, denial, raising):
    plugins = governed_plugins
    source = plugins / "sample.py"
    hook = (
        "raise RuntimeError('rejected module hook')"
        if raising
        else "return 'changed_name'"
    )
    source.write_text(
        source.read_text() + "del __name__\n"
        "def __getattr__(name):\n"
        "    if name == '__name__':\n"
        f"        Path({str(plugins.parent / 'discard-hook')!r}).write_text('called')\n"
        f"        {hook}\n"
        "    raise AttributeError(name)\n"
    )
    _, public = signed_manifest(plugins)
    manager = managers.PluginManager(str(plugins))
    assert manager.load_plugin("sample")
    module = manager._plugin_modules["sample"]
    registrations = [
        name for name, value in list(sys.modules.items()) if value is module
    ]
    assert registrations
    assert not (plugins.parent / "discard-hook").exists()
    if denial == "revocation":
        state = plugins.parent / "state"
        state.mkdir(exist_ok=True)
        (state / "revocations.json").write_text(json.dumps({"pubkeys": [public]}))
    else:
        intent = IntentDeclaration(
            requester="plugin:sample",
            subsystem="plugin_manager",
            action="plugin.execute",
            target="sample",
            purpose="synthetic containment",
            capabilities=("execute",),
            evidence=("plugin:sample",),
        )
        record_containment(intent, ContainmentAction.DISABLE_PLUGIN, reason="synthetic")
    assert manager.execute_plugin("sample") is None
    assert not (plugins.parent / "discard-hook").exists()
    assert manager.plugin_states["sample"] == managers.PluginState.DISABLED
    assert "sample" not in manager.plugins
    assert not any(name in sys.modules for name in registrations)
