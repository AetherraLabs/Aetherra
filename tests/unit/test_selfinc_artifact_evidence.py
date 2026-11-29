"""Artifact trust must come from current supported evidence, never file location."""

# Standard library imports
import base64
import hashlib
import hmac
import json
from dataclasses import replace
from pathlib import Path

# Third party imports
import pytest

# Aetherra imports
from Aetherra.security import plugin_signing, script_signing
from aetherra_self_incorporation import (
    ClassificationResult,
    FileItem,
    ItemType,
    SafetyDecision,
    SelfIncorporationConfig,
    SelfIncorporationService,
    TrustTier,
)

SECRET = "synthetic-selfinc-test-key"


@pytest.fixture
def service(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    for key, value in {
        "HOME": str(tmp_path),
        "USERPROFILE": str(tmp_path),
        "AETHERRA_STATE_DIR": str(tmp_path / "state"),
        "AETHERRA_POLICY_HOME": str(tmp_path / ".aetherra/policy"),
        "AETHERRA_PROFILE": "test",
        "AETHERRA_SELFINC_ENABLED": "1",
        "AETHERRA_SELFINC_STRICT": "1",
        "AETHERRA_SELFINC_TRUST_MODE": "strict",
        "AETHERRA_HMR_ENABLED": "0",
        "AETHERRA_GUARDIAN_MODE": "enforcing",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(script_signing, "get_key", lambda name: SECRET)
    config = SelfIncorporationConfig()
    config.capabilities_policy_path.write_text(
        json.dumps(
            {
                "allowed_capabilities": ["aether_script", "plugin_interface"],
                "denied_capabilities": [],
                "restricted_capabilities": [],
            }
        ),
        encoding="utf-8",
    )
    return SelfIncorporationService(config)


def script(service, *, signed=True, newline="\n", name="fixture"):
    body = f'goal "Observe synthetic {name}"{newline}'
    signature = hmac.new(SECRET.encode(), body.encode(), hashlib.sha256).hexdigest()
    text = f"# @signature: {signature}{newline}{body}" if signed else body
    path = Path.cwd() / f"{name}.aether"
    path.write_bytes(text.encode())
    return record(service, path, ItemType.AETHER, ["aether_script"])


def record(service, path, kind, capabilities):
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    item = FileItem(
        digest,
        str(path),
        digest,
        len(data),
        path.stat().st_mtime,
        kind,
        "aether" if path.suffix == ".aether" else "python",
    )
    classification = ClassificationResult(digest, kind, capabilities, confidence=1.0)
    service.code_index.store_file(item)
    service.classification_index.store_classification(classification)
    return item, classification


def plugin(service, *, bound=True):
    path = Path.cwd() / "fixture_plugin.py"
    path.write_text("def run():\n    return 7\n", encoding="utf-8")
    public, private = plugin_signing.generate_keypair(bytes(range(32)))
    manifest = {"name": "fixture", "version": "1.0.0"}
    if bound:
        manifest.update(
            code_files=[path.name],
            code_hash=hashlib.sha256(path.read_bytes()).hexdigest(),
        )
    signed = plugin_signing.sign_manifest(manifest, private)
    (path.parent / "plugin.json").write_text(json.dumps(signed), encoding="utf-8")
    return (*record(service, path, ItemType.PLUGIN, ["plugin_interface"]), public)


@pytest.mark.parametrize(
    "location", ["Aetherra/aetherra_core", "src/lyrixa", "ordinary"]
)
def test_unsigned_location_never_proves_verification(service, location):
    path = Path.cwd() / location / "fixture.py"
    path.parent.mkdir(parents=True)
    path.write_text("def value():\n    return 1\n", encoding="utf-8")
    item, classification = record(service, path, ItemType.UTILITY, [])
    decision = service.security_gate.evaluate_security(item, classification)
    assert decision.verified is False
    assert decision.signing["signature_valid"] is False
    assert decision.trust_tier is TrustTier.QUARANTINED


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_current_hmac_script_can_be_verified(service, newline):
    item, classification = script(service, newline=newline)
    decision = service.security_gate.evaluate_security(item, classification)
    assert decision.verified is True
    assert decision.signing["signature_valid"] is True
    assert decision.trust_tier is TrustTier.VERIFIED


@pytest.mark.parametrize(
    "failure", ["unsigned", "tampered", "missing", "no_key", "dev_key"]
)
def test_strict_scripts_fail_closed(service, monkeypatch, failure):
    item, classification = script(service, signed=failure != "unsigned")
    path = Path(item.path)
    if failure == "tampered":
        path.write_bytes(path.read_bytes() + b"# changed\n")
    elif failure == "missing":
        path.unlink()
    elif failure == "no_key":
        monkeypatch.setattr(script_signing, "get_key", lambda name: None)
    elif failure == "dev_key":
        monkeypatch.setattr(script_signing, "get_key", lambda name: None)
        path.write_text(
            script_signing.embed_signature('goal "dev fixture"\n'), encoding="utf-8"
        )
        item, classification = record(service, path, ItemType.AETHER, ["aether_script"])
    decision = service.security_gate.evaluate_security(item, classification)
    assert decision.verified is False
    assert decision.trust_tier is TrustTier.QUARANTINED


def test_plugin_signature_binds_the_selected_artifact(service):
    item, classification, _ = plugin(service)
    decision = service.security_gate.evaluate_security(item, classification)
    assert decision.verified is True
    assert decision.trust_tier in (TrustTier.VERIFIED, TrustTier.STANDARD)


@pytest.mark.parametrize(
    "failure", ["unbound", "changed", "revoked", "no_backend", "malformed_revocations"]
)
def test_plugin_failures_cannot_be_verification(service, monkeypatch, failure):
    item, classification, public = plugin(service, bound=failure != "unbound")
    if failure == "changed":
        Path(item.path).write_text("def run():\n    return 8\n", encoding="utf-8")
    elif failure in ("revoked", "malformed_revocations"):
        content = (
            json.dumps({"pubkeys": [public]}) if failure == "revoked" else "{broken"
        )
        (Path.cwd() / "state/revocations.json").write_text(content, encoding="utf-8")
    elif failure == "no_backend":
        monkeypatch.setattr(plugin_signing, "NACL", False)
        monkeypatch.setattr(plugin_signing, "CRYPTO", False)
        monkeypatch.setenv("AETHERRA_SIGNING_STRICT", "0")
        monkeypatch.setenv("AETHERRA_PROD_UNSAFE_ALLOW", "1")
    decision = service.security_gate.evaluate_security(item, classification)
    assert decision.verified is False
    assert decision.trust_tier is TrustTier.QUARANTINED


@pytest.mark.parametrize("policy", ["missing", "malformed", "deny"])
def test_current_explicit_capability_policy_is_required(service, policy):
    item, classification = script(service)
    path = service.config.capabilities_policy_path
    if policy == "missing":
        path.unlink()
    else:
        path.write_text(
            (
                "{broken"
                if policy == "malformed"
                else json.dumps({"allowed_capabilities": []})
            ),
            encoding="utf-8",
        )
    decision = service.security_gate.evaluate_security(item, classification)
    assert decision.capability_ok is False
    assert decision.trust_tier is TrustTier.QUARANTINED


@pytest.mark.asyncio
async def test_evaluation_replaces_persisted_path_trust(service):
    item, classification = script(service, signed=False)
    service.safety_index.store_decision(
        SafetyDecision(
            item.id,
            verified=True,
            signing={"method": "path_based_trust"},
            capability_ok=True,
            trust_tier=TrustTier.VERIFIED,
        )
    )
    result = await service.trigger_security_eval()
    assert result["evaluated"] == 1
    current = service.safety_index.get_decision(item.id)
    assert current.verified is False
    assert current.trust_tier is TrustTier.QUARANTINED
    assert item.id in service.quarantine_manager.quarantined_items
    assert Path(
        item.path
    ).exists()  # Quarantine records evidence; it does not move source.


@pytest.mark.asyncio
async def test_planning_refreshes_stored_decision_after_key_change(
    service, monkeypatch
):
    item, classification = script(service)
    service.safety_index.store_decision(
        service.security_gate.evaluate_security(item, classification)
    )
    monkeypatch.setattr(script_signing, "get_key", lambda name: "rotated-synthetic-key")
    plan = await service._run_integration_planning()
    assert plan["actions"] == []
    assert service.safety_index.get_decision(item.id).verified is False


@pytest.mark.asyncio
async def test_strict_executor_rechecks_after_planning_before_mutation(
    service, monkeypatch
):
    item, classification = script(service)
    service.safety_index.store_decision(
        service.security_gate.evaluate_security(item, classification)
    )
    plan = await service._run_integration_planning()
    assert len(plan["actions"]) == 1
    plan["approved_scope"] = service.core_integrator.plan_scope_lock(plan)
    Path(item.path).write_bytes(
        Path(item.path).read_bytes() + b"# changed after planning\n"
    )
    effects = []

    async def mutation(*args, **kwargs):
        effects.append("executed")
        return {"status": "applied"}

    monkeypatch.setattr(service.core_integrator, "_dispatch_action", mutation)
    result = await service.core_integrator.execute_plan(plan)
    assert result["ok"] is False
    assert result["status"] == "evidence_unavailable"
    assert effects == []


def test_verification_errors_do_not_disclose_exception_payload(
    service, monkeypatch, caplog
):
    item, classification = script(service)

    def fail(*args, **kwargs):
        raise RuntimeError("PRIVATE-KEY-PATH-AND-PAYLOAD")

    monkeypatch.setattr(script_signing, "verify_embedded_signature", fail)
    decision = service.security_gate.evaluate_security(item, classification)
    assert decision.trust_tier is TrustTier.QUARANTINED
    assert "PRIVATE-KEY-PATH-AND-PAYLOAD" not in json.dumps(decision.signing)
    assert "PRIVATE-KEY-PATH-AND-PAYLOAD" not in caplog.text


@pytest.mark.parametrize("code_hash", ["", "not-a-hash"])
def test_plugin_requires_a_nonempty_content_binding(service, code_hash):
    item, classification, _ = plugin(service)
    _, private = plugin_signing.generate_keypair(bytes(range(32)))
    manifest = {
        "name": "fixture",
        "version": "1.0.0",
        "code_files": [Path(item.path).name],
        "code_hash": code_hash,
    }
    (Path(item.path).parent / "plugin.json").write_text(
        json.dumps(plugin_signing.sign_manifest(manifest, private)), encoding="utf-8"
    )
    decision = service.security_gate.evaluate_security(item, classification)
    assert decision.verified is False
    assert decision.trust_tier is TrustTier.QUARANTINED


def test_missing_policy_is_not_an_explicit_empty_capability_grant(service):
    item, classification = script(service)
    service.config.capabilities_policy_path.unlink()
    classification = replace(classification, declared_capabilities=[])
    decision = service.security_gate.evaluate_security(item, classification)
    assert decision.capability_ok is False
    assert decision.trust_tier is TrustTier.QUARANTINED


@pytest.mark.asyncio
async def test_planning_cannot_release_a_persisted_quarantine(service):
    item, classification = script(service)
    service.safety_index.store_decision(
        SafetyDecision(
            item.id, trust_tier=TrustTier.QUARANTINED, reasons=["review_required"]
        )
    )
    plan = await service._run_integration_planning()
    assert plan["actions"] == []
    assert (
        service.safety_index.get_decision(item.id).trust_tier is TrustTier.QUARANTINED
    )


@pytest.mark.asyncio
async def test_restart_rechecks_current_key_without_replaying_evaluation(service):
    # Standard library imports
    import os
    import subprocess
    import sys

    item, classification = script(service)
    decision = service.security_gate.evaluate_security(item, classification)
    assert decision.verified
    service.safety_index.store_decision(decision)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2])
    env["AETHERRA_AETHER_SCRIPT_SIGNING_SECRET"] = "rotated-synthetic-key"
    worker = """
import asyncio, json
from aetherra_self_incorporation import SelfIncorporationService
s = SelfIncorporationService()
p = asyncio.run(s._run_integration_planning())
d = s.safety_index.get_decision(s.code_index.list_files()[0].id)
print(json.dumps({'actions': len(p['actions']), 'verified': d.verified, 'tier': d.trust_tier.value}))
"""
    result = subprocess.run(
        [sys.executable, "-c", worker],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout.splitlines()[-1]) == {
        "actions": 0,
        "verified": False,
        "tier": "quarantined",
    }


@pytest.mark.asyncio
async def test_quarantine_audit_contains_remediation_without_paths(service):
    # Standard library imports
    import sqlite3

    item, _ = script(service, signed=False)
    await service.trigger_security_eval()
    with sqlite3.connect(service.audit_ledger.db_path) as db:
        rows = db.execute(
            "SELECT target_json, result_json FROM audit_records WHERE action='quarantine'"
        ).fetchall()
    assert len(rows) == 1
    assert item.path not in str(rows)
    assert "signature" in json.loads(rows[0][1])["reason"].lower()
    assert json.loads(rows[0][0])["file_id"] == item.id


@pytest.mark.asyncio
async def test_strict_plugin_execution_requires_a_bound_loader(service):
    # Aetherra imports
    from Aetherra.plugins.manager import PluginManager

    item, classification, _ = plugin(service)
    service.safety_index.store_decision(
        service.security_gate.evaluate_security(item, classification)
    )
    loaded = Path.cwd() / "loaded"
    loaded.mkdir()
    marker = Path.cwd() / "unverified-import.txt"
    (loaded / Path(item.path).name).write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).write_text('imported')\n",
        encoding="utf-8",
    )
    service.inject_systems(
        service_registry=None,
        kernel_loop=None,
        agent_orchestrator=None,
        plugin_manager=PluginManager(loaded),
    )
    plan = await service._run_integration_planning()
    assert len(plan["actions"]) == 1
    result = await service.core_integrator.execute_plan(plan)
    assert result["ok"] is False
    assert result["reason"] == "strict_dispatch_unbound"
    assert not marker.exists()


@pytest.mark.asyncio
async def test_strict_executor_rejects_action_classification_mismatch(
    service, monkeypatch
):
    item, classification = script(service)
    service.safety_index.store_decision(
        service.security_gate.evaluate_security(item, classification)
    )
    plan = await service._run_integration_planning()
    plan["actions"][0].action = "register_agent"
    effects = []

    async def dispatch(*args):
        effects.append(True)
        return {"status": "applied"}

    monkeypatch.setattr(service.core_integrator, "_dispatch_action", dispatch)
    result = await service.core_integrator.execute_plan(plan)
    assert result["ok"] is False
    assert effects == []


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["artifact", "key", "policy"])
async def test_each_action_rechecks_evidence_after_previous_action(
    service, monkeypatch, change
):
    for name in ("first", "second"):
        item, classification = script(service, name=name)
        service.safety_index.store_decision(
            service.security_gate.evaluate_security(item, classification)
        )
    plan = await service._run_integration_planning()
    assert len(plan["actions"]) == 2
    later = service.code_index.get_file(plan["actions"][1].target["file_id"])
    calls = []

    async def dispatch(action, target, deps, dry_run):
        calls.append(target["file_id"])
        if change == "artifact":
            Path(later.path).write_bytes(Path(later.path).read_bytes() + b"# changed\n")
        elif change == "key":
            monkeypatch.setattr(script_signing, "get_key", lambda name: "changed-key")
        else:
            service.config.capabilities_policy_path.unlink(missing_ok=True)
        return {"status": "applied"}

    monkeypatch.setattr(service.core_integrator, "_dispatch_action", dispatch)
    result = await service.core_integrator.execute_plan(plan)
    assert result["ok"] is False
    assert result["applied"] == 1
    assert len(calls) == 1
    assert result["status"] == "evidence_unavailable"


@pytest.mark.asyncio
async def test_script_rechecks_after_async_service_resolution(service, monkeypatch):
    # Aetherra imports
    import aetherra_script_service

    item, classification = script(service)
    service.safety_index.store_decision(
        service.security_gate.evaluate_security(item, classification)
    )
    plan = await service._run_integration_planning()
    calls = []

    class Runner:
        async def execute_script_file(self, path):
            calls.append(path)
            return {"success": True}

    async def resolve(*args):
        Path(item.path).write_bytes(Path(item.path).read_bytes() + b"# changed\n")
        return Runner()

    monkeypatch.setattr(aetherra_script_service, "get_aether_script_service", resolve)
    result = await service.core_integrator.execute_plan(plan)
    assert result["ok"] is False
    assert result["status"] == "evidence_unavailable"
    assert calls == []


@pytest.mark.asyncio
async def test_strict_script_dispatch_uses_the_verified_indexed_path(service):
    item, classification = script(service)
    service.safety_index.store_decision(
        service.security_gate.evaluate_security(item, classification)
    )
    plan = await service._run_integration_planning()
    seen = []

    class Runner:
        async def execute_script_file(self, path):
            seen.append((path, hashlib.sha256(Path(path).read_bytes()).hexdigest()))
            return {"success": True}

    service.aether_script_service = Runner()
    result = await service.core_integrator.execute_plan(plan)
    assert result["ok"] is True
    assert result["applied"] == 1
    assert seen == [(item.path, item.hash)]


@pytest.mark.asyncio
async def test_script_resolution_cannot_switch_the_verified_index_path(
    service, monkeypatch
):
    # Aetherra imports
    import aetherra_script_service

    item, classification = script(service)
    service.safety_index.store_decision(
        service.security_gate.evaluate_security(item, classification)
    )
    plan = await service._run_integration_planning()
    original = Path(item.path)
    duplicate = original.with_name("duplicate.aether")
    duplicate.write_bytes(original.read_bytes())
    calls = []

    class Runner:
        async def execute_script_file(self, path):
            calls.append(path)
            return {"success": True}

    async def resolve(*args):
        service.code_index.store_file(replace(item, path=str(duplicate)))
        original.write_bytes(original.read_bytes() + b"# changed after selection\n")
        return Runner()

    monkeypatch.setattr(aetherra_script_service, "get_aether_script_service", resolve)
    result = await service.core_integrator.execute_plan(plan)
    assert calls == []
    assert result["ok"] is False
    assert result["status"] == "evidence_unavailable"


def test_legacy_multifile_hash_cannot_prove_individual_artifact_bytes(service):
    first = Path.cwd() / "a.py"
    second = Path.cwd() / "b.py"
    first.write_bytes(b"VALUE = 1\n")
    second.write_bytes(b"VALUE = 2\n")
    aggregate = plugin_signing.compute_files_hash([str(first), str(second)])
    _, private = plugin_signing.generate_keypair(bytes(range(32)))
    manifest = plugin_signing.sign_manifest(
        {
            "name": "multi",
            "code_files": ["a.py", "b.py"],
            "code_hash": aggregate,
        },
        private,
    )
    (first.parent / "plugin.json").write_text(json.dumps(manifest), encoding="utf-8")
    first.write_bytes(first.read_bytes() + second.read_bytes())
    second.write_bytes(b"")
    assert plugin_signing.compute_files_hash([str(first), str(second)]) == aggregate
    item, classification = record(service, first, ItemType.PLUGIN, ["plugin_interface"])
    decision = service.security_gate.evaluate_security(item, classification)
    assert decision.verified is False
    assert decision.trust_tier is TrustTier.QUARANTINED


@pytest.mark.asyncio
async def test_normal_integration_response_preserves_evidence_denial(
    service, monkeypatch
):
    # Standard library imports
    from unittest.mock import AsyncMock

    monkeypatch.setenv("AETHERRA_WORKSPACE_ROOT", str(Path.cwd()))
    item, classification, _ = plugin(service)
    service.safety_index.store_decision(
        service.security_gate.evaluate_security(item, classification)
    )
    monkeypatch.setattr(
        service,
        "_evaluate_plan_ethics",
        AsyncMock(
            return_value={
                "overall_score": 0.95,
                "risk_factors": [],
                "reasoning": [],
            }
        ),
    )
    result = await service.trigger_integrate(dry_run=True)
    assert result["ok"] is False
    assert result["status"] == "evidence_unavailable"
    assert result["reason"] == "strict_dispatch_unbound"
    assert result["applied"] == 0


def test_legacy_hash_fallback_cannot_prove_selected_plugin_bytes(service, monkeypatch):
    item, classification, _ = plugin(service)
    unavailable_hash = hashlib.sha256(b"MISSING:synthetic-plugin-file").hexdigest()
    _, private = plugin_signing.generate_keypair(bytes(range(32)))
    manifest = plugin_signing.sign_manifest(
        {
            "name": "fixture",
            "code_files": [Path(item.path).name],
            "code_hash": unavailable_hash,
        },
        private,
    )
    (Path(item.path).parent / "plugin.json").write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    # Inject the legacy helper's unavailable-file result. The adapter must bind
    # the signature to bytes it actually read, independently of that fallback.
    monkeypatch.setattr(
        plugin_signing, "compute_files_hash", lambda paths: unavailable_hash
    )
    decision = service.security_gate.evaluate_security(item, classification)
    assert decision.verified is False
    assert decision.trust_tier is TrustTier.QUARANTINED


@pytest.mark.parametrize("backend", ["nacl", "cryptography"])
@pytest.mark.parametrize("field", ["manifest", "revocations"])
@pytest.mark.parametrize("encoding", ["newline", "ignored_character", "pad_bits"])
def test_revocation_cannot_be_escaped_by_key_encoding(
    service, monkeypatch, backend, field, encoding
):
    item, classification, public = plugin(service)
    monkeypatch.setattr(plugin_signing, "NACL", backend == "nacl")
    path = Path.cwd() / "plugin.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    assert plugin_signing.verify_plugin_signature(manifest, strict=True)
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    alternate = {
        "newline": public + "\n",
        "ignored_character": public + "!",
        "pad_bits": public[:-2] + alphabet[alphabet.index(public[-2]) ^ 1] + "=",
    }[encoding]
    assert alternate != public
    assert base64.b64decode(alternate) == base64.b64decode(public)
    if field == "manifest":
        manifest["pubkey"] = alternate
        path.write_text(json.dumps(manifest), encoding="utf-8")
    (Path.cwd() / "state/revocations.json").write_text(
        json.dumps({"pubkeys": [alternate if field == "revocations" else public]}),
        encoding="utf-8",
    )
    assert plugin_signing.verify_plugin_signature(manifest, strict=True) is False
    decision = service.security_gate.evaluate_security(item, classification)
    assert decision.verified is False
    assert decision.trust_tier is TrustTier.QUARANTINED
