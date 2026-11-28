"""Normal launch policy must not select fabricated validator observations."""

# Standard library imports
import asyncio
import os
from unittest.mock import AsyncMock

# Third party imports
import pytest

# Aetherra imports
from aetherra_os_launcher import AetherraOSLauncher


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("mode", "no_fake"), [("full", "0"), ("full", "1"), ("minimal", "1")]
)
async def test_launch_disables_validator_overrides_before_registry(
    monkeypatch, tmp_path, mode, no_fake
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AETHERRA_SKIP_LAUNCHER_AI_DEFAULTS", "1")
    monkeypatch.setenv("AETHERRA_NO_FAKE_DATA", no_fake)
    monkeypatch.setenv("AETHERRA_QFAC_VALIDATOR_FAKE", "1")
    monkeypatch.setenv("AETHERRA_QFAC_VALIDATOR_FAKE_GREEN", "99")
    monkeypatch.setenv("AETHERRA_QFAC_VALIDATOR_FAKE_BLOCKED", "8")
    # Register every environment mutation with monkeypatch so the test cannot leak it.
    for name in (
        "AETHERRA_DISCLOSURE_TIER",
        "AETHERRA_QFAC_SHADOW_FAKE",
        "AETHERRA_QFAC_FAST_STUB",
    ):
        monkeypatch.setenv(name, os.getenv(name, "0"))
    for name in ("AETHERRA_QFAC_SHADOW_FAKE_TOTAL", "AETHERRA_QFAC_SHADOW_FAKE_RECENT"):
        monkeypatch.delenv(name, raising=False)
    launcher = AetherraOSLauncher()
    observed = {}

    async def inspect_and_stop():
        observed.update(
            {
                key: os.getenv(key)
                for key in (
                    "AETHERRA_QFAC_VALIDATOR_FAKE",
                    "AETHERRA_QFAC_VALIDATOR_FAKE_GREEN",
                    "AETHERRA_QFAC_VALIDATOR_FAKE_BLOCKED",
                )
            }
        )
        raise asyncio.CancelledError

    monkeypatch.setattr(launcher, "_emit_boot_presence", AsyncMock())
    monkeypatch.setattr(launcher, "_initialize_service_registry", inspect_and_stop)
    monkeypatch.setattr(launcher, "_graceful_shutdown", AsyncMock())
    with pytest.raises(asyncio.CancelledError):
        await launcher.launch_full_os({"mode": mode})
    assert observed == {
        "AETHERRA_QFAC_VALIDATOR_FAKE": "0",
        "AETHERRA_QFAC_VALIDATOR_FAKE_GREEN": None,
        "AETHERRA_QFAC_VALIDATOR_FAKE_BLOCKED": None,
    }
