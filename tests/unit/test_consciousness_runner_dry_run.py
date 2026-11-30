# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2025 Aetherra Labs and Contributors

"""Exercise the real runner handoff with synthetic capabilities and OS sensors."""

# Standard library imports
import builtins
import functools
import json
import sys
import types

# Third party imports
import pytest

# Aetherra imports
from Aetherra.consciousness.core import consciousness_core as core_module
from Aetherra.consciousness.core.types import Intent
from Aetherra.runners import run_consciousness as runner
from Aetherra.safety_envelope import Actuator, dry_run_registry
from Aetherra.safety_envelope.capability_registry import Capability, CapabilityRegistry


class HandoffComplete(BaseException):
    """Bound startup immediately after exercising the actual core/actuator handoff."""


@pytest.fixture
def harness(monkeypatch, tmp_path):
    monkeypatch.setenv("AETHERRA_DRY_RUN_CAPS", "1")
    monkeypatch.setenv("AETHERRA_GUARDIAN_MODE", "enforcing")
    monkeypatch.setenv("AETHERRA_REQUIRE_CAPABILITIES", "1")
    monkeypatch.setenv("AETHERRA_WORKSPACE_ROOT", str(tmp_path))
    monkeypatch.setenv("AETHERRA_POLICY_HOME", str(tmp_path / "policy"))
    monkeypatch.delenv("AETHERRA_PRINCIPAL", raising=False)
    monkeypatch.delenv("AETHERRA_GUARDIAN_APPROVAL_ID", raising=False)
    monkeypatch.setattr(runner.config, "AUTONOMY_MODE", "assist")
    monkeypatch.setattr(runner.config, "SAFETY_ENVELOPE_ENABLED", True)
    # Real continuity implementation, with persistence explicitly disabled in this
    # bounded startup probe. No real OS adapters or default capability runs.
    monkeypatch.setattr(
        core_module,
        "ContinuityMemory",
        functools.partial(core_module.ContinuityMemory, path=None),
    )
    state = {"adapters": [], "buses": 0, "cores": 0, "envelope": None, "ledger": None}
    marker = tmp_path / "action-marker"
    registry = CapabilityRegistry()

    def action(args):
        marker.write_text("synthetic capability executed", encoding="utf-8")
        return {"executed": True}

    registry.register(
        Capability(
            "system.rotate_logs",
            lambda args: True,
            action,
            lambda args: {"rolled_back": False},
            lambda args: True,
        )
    )
    monkeypatch.setattr(runner, "REGISTRY", registry)
    real_bus = runner.PerceptionBus

    def bus(*args, **kwargs):
        state["buses"] += 1
        return real_bus(*args, **kwargs)

    monkeypatch.setattr(runner, "PerceptionBus", bus)

    def core(bus, envelope):
        state["cores"] += 1
        state["envelope"] = envelope
        actual = core_module.ConsciousnessCore(bus, envelope)
        actual.active_intents.append(
            Intent(
                "synthetic check",
                "rotate synthetic log",
                0.1,
                "low",
                "test",
                ["rotate_logs"],
                [],
                60,
            )
        )
        actual._maybe_act()
        if envelope:
            state["ledger"] = envelope.get_recent_ledger(1)[0]
        raise HandoffComplete

    monkeypatch.setattr(runner, "ConsciousnessCore", core)

    def platform(name):
        monkeypatch.setattr(runner.platform, "system", lambda: name)
        names = (
            ("Proc", "Disk", "EventLog", "Perf", "Service")
            if name == "Windows"
            else ("Proc", "Disk", "Journal", "FS", "Service")
        )
        module = types.ModuleType("synthetic_adapters")
        for part in names:
            adapter_name = f"{name}{part}Adapter"

            class Adapter:
                def __init__(self, *args, _name=adapter_name, **kwargs):
                    self.name = _name

                def start(self):
                    state["adapters"].append(self.name)

            setattr(module, adapter_name, Adapter)
        monkeypatch.setitem(
            sys.modules, f"Aetherra.perception_bus.adapters.{name.lower()}", module
        )

    def run():
        try:
            runner.main()
        except HandoffComplete:
            return 0
        except SystemExit as exc:
            return exc.code

    platform("Windows")
    return types.SimpleNamespace(
        run=run,
        platform=platform,
        state=state,
        marker=marker,
        registry=registry,
        root=tmp_path,
    )


def inject_failure(monkeypatch, stage, error):
    if stage == "import":
        original = builtins.__import__

        def importing(name, *args, **kwargs):
            if name == "Aetherra.safety_envelope.dry_run_registry":
                raise error
            return original(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", importing)
    elif stage == "registry":

        def registry(base):
            raise error

        monkeypatch.setattr(dry_run_registry, "DryRunCapabilityRegistry", registry)
    elif stage == "policy":

        def policy(*args, **kwargs):
            raise error

        monkeypatch.setattr(runner, "PolicyEngine", policy)
    else:

        def actuator(registry, policy):
            if isinstance(registry, dry_run_registry.DryRunCapabilityRegistry):
                raise error
            return Actuator(registry, policy)

        monkeypatch.setattr(runner, "Actuator", actuator)


@pytest.mark.parametrize("platform", ["Windows", "Linux"])
@pytest.mark.parametrize("stage", ["import", "registry", "actuator"])
def test_requested_dry_run_failure_never_reaches_live_actions(
    harness, monkeypatch, capsys, stage, platform
):
    harness.platform(platform)
    inject_failure(monkeypatch, stage, RuntimeError("private-setup-detail"))
    code = harness.run()
    assert not harness.marker.exists(), "live capability selected after dry-run failure"
    assert code == 1
    assert harness.state["buses"] == 0
    assert harness.state["adapters"] == []
    assert harness.state["cores"] == 0
    output = capsys.readouterr()
    assert "private-setup-detail" not in output.out + output.err
    assert "dry_run_initialization_failed" in output.err


def test_requested_dry_run_policy_failure_is_sanitized_before_startup(
    harness, monkeypatch, capsys
):
    inject_failure(monkeypatch, "policy", ValueError("private-policy-detail"))
    assert harness.run() == 1
    assert harness.state["buses"] == harness.state["cores"] == 0
    assert harness.state["adapters"] == []
    output = capsys.readouterr()
    assert "private-policy-detail" not in output.out + output.err


@pytest.mark.parametrize("error", [KeyboardInterrupt(), SystemExit(23)])
def test_dry_run_cancellation_does_not_start_resources(harness, monkeypatch, error):
    inject_failure(monkeypatch, "registry", error)
    if isinstance(error, KeyboardInterrupt):
        with pytest.raises(KeyboardInterrupt):
            harness.run()
    else:
        assert harness.run() == 23
    assert harness.state["buses"] == harness.state["cores"] == 0
    assert harness.state["adapters"] == []
    assert not harness.marker.exists()


@pytest.mark.parametrize("dry_run", ["0", "1"])
def test_selected_registry_reaches_real_guardian_and_actuator(
    harness, monkeypatch, dry_run
):
    monkeypatch.setenv("AETHERRA_DRY_RUN_CAPS", dry_run)
    assert harness.run() == 0
    assert harness.marker.exists() is (dry_run == "0")
    assert len(harness.state["adapters"]) == 5
    ledger = harness.state["ledger"]
    assert ledger.policy_decision == "allowed"
    assert len(ledger.actions) == 1
    assert ledger.actions[0]["result"] == (
        {"executed": True}
        if dry_run == "0"
        else {
            "dry_run": True,
            "capability": "system.rotate_logs",
            "args": {"service": "syslog"},
        }
    )
    entries = [
        json.loads(line)
        for line in (harness.root / ".aetherra/security/audit.jsonl")
        .read_text()
        .splitlines()
    ]
    assert any(
        e["details"].get("intent", {}).get("action")
        == "consciousness.autonomy_plan_execute"
        for e in entries
    )


@pytest.mark.parametrize("dry_run", ["0", "1"])
def test_guardian_denial_still_prevents_actions(harness, monkeypatch, dry_run):
    monkeypatch.setenv("AETHERRA_DRY_RUN_CAPS", dry_run)
    monkeypatch.setenv("AETHERRA_PRINCIPAL", "a3:unprivileged")
    with pytest.raises(PermissionError, match="guardian_denied"):
        harness.run()
    assert not harness.marker.exists()
    assert harness.state["envelope"].ledger_history == []


@pytest.mark.parametrize(("mode", "enabled"), [("observe", True), ("assist", False)])
def test_observe_or_disabled_envelope_never_loads_dry_run(
    harness, monkeypatch, mode, enabled
):
    monkeypatch.setattr(runner.config, "AUTONOMY_MODE", mode)
    monkeypatch.setattr(runner.config, "SAFETY_ENVELOPE_ENABLED", enabled)
    inject_failure(
        monkeypatch, "import", AssertionError("dry-run import must not occur")
    )
    assert harness.run() == 0
    assert harness.state["envelope"] is None
    assert not harness.marker.exists()


@pytest.mark.parametrize("optimized", [False, True])
def test_module_entrypoint_returns_failure_without_fallback(harness, optimized):
    # Standard library imports
    import os
    import subprocess
    from pathlib import Path

    script = """
import builtins
import platform
import runpy
from Aetherra.consciousness.core import consciousness_core

def reached_core(*args, **kwargs):
    raise SystemExit(91)

consciousness_core.ConsciousnessCore = reached_core
platform.system = lambda: 'Probe'
original = builtins.__import__

def importing(name, *args, **kwargs):
    if name == 'Aetherra.safety_envelope.dry_run_registry':
        raise ImportError('private-import-detail')
    return original(name, *args, **kwargs)

builtins.__import__ = importing
runpy.run_module('Aetherra.runners.run_consciousness', run_name='__main__')
"""
    env = dict(
        os.environ,
        AETHERRA_AUTONOMY_MODE="assist",
        AETHERRA_SAFETY_ENVELOPE="1",
        AETHERRA_DRY_RUN_CAPS="1",
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    result = subprocess.run(
        [sys.executable, *(["-O"] if optimized else []), "-c", script],
        cwd=Path(__file__).resolve().parents[2],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert "dry_run_initialization_failed" in result.stderr
    assert "private-import-detail" not in result.stdout + result.stderr
    assert "Traceback" not in result.stderr
    assert "Consciousness online" not in result.stdout
