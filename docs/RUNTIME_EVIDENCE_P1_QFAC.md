# P1 — QFAC validator evidence correction

Status: **Focused P1 correction; pre-publication evidence below, publication checks tracked in the PR.**
Reviewed date: 2026-11-28 (America/Denver). Owner: Runtime / Hub-QFAC maintainers.
Scope: DEV-QFAC-001 / [#389](https://github.com/AetherraLabs/Aetherra/issues/389), the validator portion of RI-012.
This is the first bounded P1 correction after [P0](RUNTIME_EVIDENCE_P0_TRACE.md), not completion of P0/P1
or a change to Stage 21 supervised internal-alpha acceptance.

## Contract and implementation

The real CLI `main()` → `launch_full_os` → Hub `/metrics` → registered `qfac_validator.get_status()`
path remains. Full/no-fake launch now sets the retired validator override flag to `0`, not `1`, and still
clears its fake counts. The metrics consumer ignores all three old validator override variables in every
profile. Tests use labeled registry fixtures rather than environment-generated observations.

The existing counter names/types remain. Both counts must be finite, nonnegative whole-number Python
integers/floats; invalid/partial results are unavailable as a pair. Unavailable counts are `NaN`, with
`aetherra_qfac_validator_available 0` and a bounded status reason. Measured zero is `0.0` with availability
`1`. Every scrape consults the current registered identity; no last-good cache, provider construction,
async work, fallback validator or invented timestamp is introduced. Validator failures log a fixed,
redacted diagnostic. See the [metric contract](METRICS_REFERENCE.md#qfac-validator-observations).

Availability describes a usable snapshot, not provider authenticity, observation freshness, backend
health, cryptographic verification or authority to act. The existing synchronous interface must return
promptly; this correction does not add cancellation or a timeout around a blocking provider.

## Source-bound before and after

Base: `main@3724be57e8cc512d1c9557d614b079177e144c37` (0.5.0-beta.27), Windows / Python 3.13.7.
The [structured receipt](evidence/runtime_evidence_p1_qfac_2026-11-28.json) records corrected source-file
hashes, the unchanged P0 probe hash, commands, effective flags and raw-log hashes. Corrected results are
from the pre-publication working tree on that base, not from unchanged main. Raw logs stay outside the checkout.

The same existing offline probe exercised three fresh full-mode profiles: Self-Incorporation unset,
explicitly enabled and explicitly disabled. They use the existing isolated test profile, Guardian/default-deny
capabilities and strict signing; explicit-enable/disable children start with `NO_FAKE_DATA=0` so full mode
itself must normalize the flags. No validator was registered at boot. The injected validator is a clearly
labeled synthetic fixture, not evidence of a real backend.

| Observation, in all three profiles | Unchanged main | Corrected runtime |
| --- | --- | --- |
| Effective validator override | `1` | `0` |
| Registered fixture reports 17 green / 4 blocked | `0/0` | `17/4`, available `1` |
| No registered validator | `0/0`, no validity signal | `NaN/NaN`, available `0`, state `unavailable` |
| Status getter raises | `0/0`, no validity signal | `NaN/NaN`, available `0`, state `probe_error` |
| Control sets override to `0` | `17/4` | Still `17/4` |
| CLI process settlement | All exit `0`, 10.05–12.06 s | All exit `0`, 8.88–8.92 s |

HTTP 200 means the scrape completed, not successful validation. The probe's unauthenticated apply stays
401. Enabled Self-Incorporation profiles retain authenticated disclosure denial (403), direct Guardian
denial and zero execution-tripwire calls. Existing Self-Incorporation trust/opt-in defects remain visible
and OPEN; this change does not correct them or attribute historical shutdown failures to QFAC.

## Reproduction and regression evidence

From this checkout with the repository's test dependencies already installed:

```powershell
python tools/inspect_runtime_evidence_p0.py --output ../p1-qfac-new-profile
python -m pytest -q -o addopts= `
  tests/unit/test_metrics_read_only_snapshot.py `
  tests/unit/test_launcher_qfac_validator.py `
  tests/unit/test_metrics_reference_sync.py `
  tests/capabilities/test_qfac_validator_shadow_schema.py `
  tests/unit/test_selfinc_integration_guardian.py `
  tests/unit/test_signature_verifier_audit_privacy.py `
  tests/tools/test_release_signing.py
```

The probe output path must not exist. It uses the real launcher CLI with `--mode full --no-gui --config`
and fresh isolated local state, offline generation and denied external network; it requests an automated
stop and enforces its unchanged 60-second process-settlement deadline. It is not a physical Ctrl+C check.
Its historical parser writes Python JSON `NaN`; the checked-in receipt encodes that sample as the string
`"NaN"` to remain strict JSON. No historical evidence or P0 probe code was changed.

Twenty-five new regression cases failed on unchanged runtime source and passed after correction. They
cover fake-variable injection across four profiles, invalid/partial/non-finite counts, missing/throwing
providers, exception redaction, async-result cleanup, full/no-fake launch normalization, measured zero,
and provider replacement/loss/recovery through the real metrics route. The focused set passed **97 tests**.
The first test-only run contained one route-import setup error; it was corrected before the final red
run (25 assertion failures). Both raw attempts remain retained; no implementation pass is inferred from
that setup error.

Publication review reran the focused selection: **97 passed**, exit `0`; documentation consistency
passed again. An independent read-only review found no actionable defects in this bounded diff.

Verification on the corrected working tree:

- Full capability suite: **170 passed, 5 skipped**, 181.75 seconds of pytest / 187.90 seconds supervised,
  exit `0` within the unchanged **290-second** budget, with no surviving owned processes. Skips retain
  missing `emotion_detector`, Windows SIGTERM behavior, two disabled-STORM cases and the STORM persistence
  limitation. None is closed by this run.
- Python quality: **0 new/edited violations**, 944 unchanged legacy files, 89 previously resolved entries;
  the fixed baseline was not modified. Documentation consistency, touched Markdown and Prometheus parser
  compatibility checks passed. `NaN` counter samples are accepted by the installed Prometheus parser.
- The repository-default full Windows suite is **incomplete**: it reached an overall local 900-second
  limit after 31 completed passes while the first personal-continuity restart test was active. Exit `124`,
  no full summary/coverage pass. This is not the five-minute capability CI budget. The retained phase and
  stack receipts do not establish a hang in that active test or a cause shared with historical incidents.
  The Windows monitor terminated two remaining owned processes; no tracked survivors remained afterward.
- All **36 pre-existing checkouts / 38 accessible pending files** retained their HEAD, index, staged diff,
  status and file hashes. Four historically inaccessible temporary directories were left untouched.
- Final expanded metric-consumer, Guardian and signing regressions: **121 passed, 2 skipped**, 67.35 seconds
  pytest / 69.79 seconds supervised, exit `0`, no surviving owned processes. The two legacy
  `test_hub_quantum_and_chat_metrics.py` fixtures skip because the unstarted compatibility server exposes
  no `app`; their generic "Flask not available" message is not proof Flask is absent. The new real-route
  validator cases and normal-launch HTTP probe execute independently of those skipped fixtures.

The expanded command, process receipts, source hashes and raw-log hashes are included in the structured
receipt. These local receipts predate publication. Final-head CI and live signing results belong in the PR;
they cannot be inferred from the local tests.

## Limits and next milestone

- No real validator backend, native Linux execution or external dashboard compatibility is claimed.
  Existing consumers must accept `NaN` and check availability instead of treating unknown as zero.
- Optional `qfac_memory_system` test/CI stub selection and its health reporting are unchanged and remain
  follow-up work under RI-012. Shadow metrics, other fabricated telemetry and the broader P0 inventory
  are not corrected by this validator-only slice.
- DEV-SELFINC-001 / #67 strict artifact evidence and persisted-decision freshness is the next authority
  milestone, before P2 embeddings. DEV-SELFINC-002 / #42 startup ownership/opt-in remains separate and OPEN.
- No browser, live-model, physical-keyboard, fresh-install or broader alpha GO is claimed. Historical
  unknown causes, Memory/C2b/Temporal contracts, Guardian, Security and approval boundaries remain intact.
- No CI workflow, five-minute capability limit, 290-second diagnostic budget, signing key or signing
  enforcement setting is changed. The local checks do not establish a live CI/release-signing pass.
