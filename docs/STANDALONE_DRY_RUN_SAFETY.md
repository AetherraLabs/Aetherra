# A3 — Standalone dry-run startup safety

Date: 2026-11-29. Status: implementation and local verification snapshot for A3 review.
Publication and CI results belong to the associated PR; merged-main verification is pending. Source baseline: `1060b5a3a05a6c4bcbbd73e64ea56c41f06dd4cd`.
Program finding: AUD-I08. Permanent record: [DEV-SAFETY-001](DEVELOPMENT_ISSUES.md#dev-safety-001--standalone-safety-envelope).

## Focused milestone after A2

A2 merged in [PR #400](https://github.com/AetherraLabs/Aetherra/pull/400) and was
verified on main, including production signing and release `0.5.0-beta.32`.
The next security slice is the standalone runner's requested dry-run setup.
Callable Coding mutation authority (AUD-I11), pending Trainer work and broader
capability verification/rollback truthfulness remain separate work.

Entry point: `python -m Aetherra.runners.run_consciousness`. This optional standalone
path is not the supported full-launcher observer's action authority. The full
launcher injects no actuator into its observer; A3 does not enable one.

## Reproduced boundary and correction

Before A3, the runner started its bus and platform adapters, then tried to build a
`DryRunCapabilityRegistry` when `AETHERRA_DRY_RUN_CAPS=1`. An exception in import,
wrapper construction or actuator construction selected `Actuator(REGISTRY, policy)`.
That is a live registry, despite the operator's requested dry-run.

The controlled baseline ran the actual runner, Core action handoff, Guardian,
PolicyEngine and Actuator. Synthetic OS adapters replace platform sensing; registered
callbacks write a marker inside a pytest temporary directory. The harness disables
continuity persistence, wraps Core construction to call its real `_maybe_act()`
handoff directly, then stops before ordinary health checks and ticks. This is a
bounded startup/action-boundary probe, not a complete runner lifecycle test.
Six Windows/Linux-branch cases executed that marker callback after injected setup
failure. Policy setup and cancellation exposed resources already started. The
initial test run was **9 failed, 6 passed**. Two separate normal/optimized module-entry
probes reached a core sentinel (exit 91) instead of failing startup (expected exit 1).
These failures remain in the [receipt](evidence/standalone_dry_run_verification_2026-11-29.json).
No real service restart, log rotation or deletion was attempted.

The runner now resolves the action backend before constructing the perception bus,
starting adapters, constructing the core or entering health/tick loops:

- With actions enabled and `AETHERRA_DRY_RUN_CAPS=1`, import, policy, registry or
  actuator initialization failure exits 1 and emits only
  `dry_run_initialization_failed: startup refused` on stderr. There is no live fallback.
- `KeyboardInterrupt` and explicit `SystemExit` propagate before those resources start.
- Observe mode or `AETHERRA_SAFETY_ENVELOPE=0` does not load the dry-run backend.
- Successful dry-run setup and the existing explicit/default non-dry-run selection
  retain their existing Core, Guardian, PolicyEngine and Actuator paths.
- The existing exact `1` flag convention is unchanged. This is not a redesign of
  configuration parsing, a policy override, or new authorization to use live capabilities.

## Important retained limits

This flag wraps capability action, verify and rollback callbacks; **preconditions
still execute**. Perception, health checks, Hub traffic, Core persistence and other
runtime effects are not a whole-process sandbox. Startup's message now states that
capability actions are simulated and preconditions remain active. Top-level Python
imports are outside the runner-owned resource-start ordering proved here.

Dry-run verification is simulated, not observed external success. The live starter
registry still contains always-true verification and no-op/irreversible rollback;
a returned ledger does not establish their advertised recovery guarantees.
AUD-I08 / DEV-SAFETY-001 therefore remains unresolved at its full scope. Its next
slice must define truthful execution, measured postconditions and rollback outcomes
for supported capabilities before broader action qualification. A3 does not change
those records, add autonomous authority, or expand Stage 21 acceptance.

## Verification and operator reproduction

Use a disposable test profile and the repository's existing test dependencies:

```powershell
python -m pytest -q -o addopts= tests/unit/test_consciousness_runner_dry_run.py
python -m pytest -q -o addopts= tests/unit/test_consciousness_core_guardian.py tests/unit/test_health_checks_guardian.py tests/unit/test_consciousness_observer_core.py tests/unit/test_consciousness_observer_lifecycle.py tests/unit/test_consciousness_runtime_guardian.py tests/unit/test_guardian_policy_engine.py tests/unit/test_guardian_approval.py tests/unit/test_guardian_containment.py tests/consciousness/test_consciousness_phase4.py tests/consciousness/test_consciousness_phase5.py tests/tools/test_release_signing.py
python -m pytest
python -m tools.python_quality
```

The focused suite initially passed **17 new cases / 123 combined cases**, including
real Guardian allow/deny and normal/optimized module-entry refusal. Windows/Linux
adapter selection is controlled test coverage on Windows, not a live Linux launch.
The receipt records subsequent full-suite/check results, exact commands, source
hashes and preservation limits. No live-provider, fresh-install, physical keyboard,
real OS-capability, or production release-signing run is claimed for this local patch.
The five-minute capability supervisor and signing workflows remain unchanged.

## Completed local checks and retained blocker

Final formatted sources passed **123 focused tests** (including all 17 new cases),
the fixed legacy Python quality gate, strict documentation architecture, documentation
consistency and 88 local file-link checks. Independent read-only review found no
critical or important code issue; its requested harness-description clarification
is included above.

The unfiltered Windows suite exited 1 after **4,691 passed, 1 failed, 49 skipped and
5 subtests passed** (pytest 2,745.11 seconds; supervised process exit 2,773.98 seconds).
Coverage was 45.30%, above the unchanged 22% requirement. It did not time out; no
owned child processes remained after supervisor cleanup. Natural child-process
shutdown is not established by this failed-run receipt. All 17 A3 cases passed inside
that run. Skips include missing
optional dependencies, Linux-only contracts, unavailable GUI/STORM paths and existing
placeholder tests; they are not positive verification.

The failure was `tests/unit/test_launcher_selfinc_modes.py::test_explicit_enabled_launcher_still_starts_and_scans`
at its expected one indexed file (actual zero). The unchanged main comparison
reproduced it: Self-Incorporation treats `env` anywhere in an absolute path as an
ignore match, including the verification directory name `safety-envelope`. Running
the same unchanged tests with a neutral temporary path, together with all new A3
cases, passed **33 tests**. The discovery implementation is byte-identical to main.
This is tracked as [DEV-SELFINC-003](DEVELOPMENT_ISSUES.md#dev-selfinc-003--discovery-ignore-substring)
under existing [issue #44](https://github.com/AetherraLabs/Aetherra/issues/44).
The full-suite result remains failed; the isolated pass does not close that defect.
No unrelated discovery fix or broad full-suite pass is claimed in A3.

The initial Python style failure and interrupted pre-format full run are retained in
the evidence history. No production behavior changed during the style correction.
Publication and CI results are recorded in the associated PR. This snapshot does not
claim clean merged-main verification.
