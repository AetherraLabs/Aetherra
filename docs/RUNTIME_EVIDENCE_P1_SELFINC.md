# P1 — Self-Incorporation artifact evidence

Status: focused correction reviewed for publication; CI results belong to the PR. Reviewed date: 2026-11-28 (America/Denver).
Scope: DEV-SELFINC-001 / [#67](https://github.com/AetherraLabs/Aetherra/issues/67), RI-013 in the
[runtime evidence plan](RUNTIME_EVIDENCE_INTEGRITY_PLAN.md). This does not complete P1 or expand alpha acceptance.

## Before and after

Base: main `7c7e0403171e003dbfa6b72cf563d5a63a3cf7be` (0.5.0-beta.28), Windows / Python 3.13.7.
The unchanged P0 CLI probe reproduced an unsigned utility becoming TRUSTED, surviving a SQLite reopen,
and entering a high-priority plan. A second evaluation skipped it. Native Windows reported `verified=false`;
the historical POSIX path-string model was not a native Linux run. Existing Guardian denial remained intact.

The same normal-launch probe now records that utility as QUARANTINED, `verified=false`, with no planned
actions. A second explicit evaluation evaluates it again. SQLite stores the corrected decision. Missing
strict capability policy is denied, including an empty capability declaration. An empty plan's historical
`status=ready` still means a planning result, not evidence that any artifact can execute.

The [structured receipt](evidence/runtime_evidence_p1_selfinc_2026-11-28.json) binds the working-tree sources,
commands, result counts and raw-log hashes. These are pre-publication results, not merged-main or CI evidence.
Raw synthetic probe/test logs remain outside the repository; no real signing secrets or private conversations
are required by this verification.

## Contract

- `SecurityGate` calls the existing Security HMAC and Ed25519 verifiers. Paths, unkeyed hashes, historical
  trust tiers and permissive development fallback cannot establish `verified=true`.
- `.aether` verification requires the configured `aether_script_signing_secret`, exact LF/CRLF body bytes,
  and a current indexed content hash. The known development secret is not evidence. Release signing uses
  a separate authority and its key is neither read nor repurposed here.
- Plugin evidence requires exactly one sibling `plugin.json` or `manifest.json`, a valid Ed25519 signature,
  and exactly one contained code file whose signed SHA-256 equals the bytes read from the selected artifact. Legacy
  multi-file aggregate hashes do not establish individual-file evidence; this adapter rejects them without
  changing the legacy manifest format. A legacy unavailable-file hash fallback is not accepted as evidence.
  Missing crypto, revocation data errors and invalid bindings deny.
- A valid embedded plugin public key demonstrates a signature, not enrollment as an approved publisher.
  Strict plugin/HMR dispatch returns `evidence_unavailable` / `strict_dispatch_unbound`: existing name-based
  loaders cannot bind execution to the verified file. This is an explicit unsupported boundary.
- Strictness means `AETHERRA_SELFINC_STRICT=1` or effective strict trust mode (including production).
  Every evaluation reloads the existing Self-Incorporation capability policy. It requires a valid explicit
  `allowed_capabilities` list; unavailable or malformed policy is not an empty grant.
- Explicit evaluations refresh persisted decisions. Planning refreshes eligible existing decisions and
  excludes prior quarantines and unevaluated files. Planning and execution do not release quarantine;
  existing explicit reevaluation/remediation and Guardian release interfaces retain their separate roles.
- Strict execution checks all targets before the first action, again before each action, and after async
  script-service resolution. The action must match its classification. The captured canonical script path
  and indexed hash must still match before execution. Changed evidence yields a denial; earlier applied
  actions remain accurately counted rather than being reported as rolled back. Normal integration responses
  preserve `evidence_unavailable` and its reason instead of retaining the plan's `ready` status.
- Existing caller signatures remain compatible through optional verifier arguments. Non-strict development
  execution behavior is preserved, while its `verified` result still requires real evidence. Authentication,
  disclosure, exact approved scope, Guardian, ethics and rollback checks remain in their existing paths.
- New verifier and policy failures use bounded reason codes. Quarantine records keep the opaque file ID
  and remediation without copying source paths, verifier exceptions or secret material into the new evidence.

## Operator reproduction

With repository test dependencies installed, from the implementation checkout:

```powershell
python -m pytest -q -o addopts= tests/unit/test_selfinc_artifact_evidence.py
python -m pytest -q -o addopts= `
  tests/unit/test_self_incorporation_security.py `
  tests/unit/test_selfinc_integration_guardian.py `
  tests/unit/test_aether_script_signing.py `
  tests/security/test_plugin_signing_fallback.py `
  tests/unit/test_signature_verifier_audit_privacy.py `
  tests/tools/test_release_signing.py
python tools/inspect_runtime_evidence_p0.py --output ../p1-selfinc-fresh-profile
```

The probe destination must not exist. It runs the existing CLI `main()` / `--mode full --no-gui --config`
with three fresh offline profiles (unset, explicit enable, explicit disable), strict signing, denied external
network and the real launcher, registry, Hub, discovery, classification, evaluation and SQLite stores.
Generation and validator data are synthetic fixtures. Stop is automated, not a physical Ctrl+C test.
No approved integration or live-model pass is inferred from denied requests.

Self-Incorporation still reads its legacy capability schema from
`Path.home() / ".aetherra/policy/capabilities.json"`. It does not yet consume the canonical Security
principal-based `allow` schema or honor `AETHERRA_POLICY_HOME` for this specific path. Do not overwrite an
operator's canonical policy to satisfy this test: tests isolate HOME/USERPROFILE and state. Convergence of
these policy interfaces remains open work; an incompatible schema fails closed in strict mode.

## Verification

The initial 23 new regressions failed against unchanged runtime and passed after correction. Added edge
and review regressions exposed missing-policy/empty-binding errors, quarantine promotion, execution freshness
and binding gaps before their fixes. Two early plugin regression attempts had fixture API-call errors;
they are retained as test setup failures, not runtime defect evidence. The corrected test then failed at the
execution boundary. Final focused result: **40 passed**; expanded compatibility/Self-Incorporation capability selection: **111 passed**.
These include real SQLite restart with a changed key, current policy/revocations, exception redaction,
Guardian compatibility, valid single-file signatures and a positive script dispatch using the indexed path.
A generation/execution test double does not establish a live provider or a new authorization grant.

- Windows capability suite: **170 passed, 5 skipped**, 180.28 seconds pytest / 186.28 seconds supervised,
  exit `0`, no surviving owned processes, within the unchanged 290-second budget. Skips retain missing
  `emotion_detector`, Windows SIGTERM behavior, two disabled-STORM cases and the STORM persistence limitation.
  This full capability run preceded the final one-line direct-hash binding guard; 40 focused and 111 related
  tests, including the Self-Incorporation capability consumer, were rerun after it.
- Fixed-baseline Python quality: **0 new/edited violations**, 942 unchanged legacy files, 91 resolved;
  the baseline is unchanged. Documentation consistency and source-to-tests checks passed. The latter used
  a temporary alternate Git index so the real index and unrelated staged changes remained untouched.
- Preservation comparison: all **38 pre-existing checkouts / 38 accessible pending files** retained HEAD,
  index, staged diff, status and file hashes. Four historically inaccessible temporary directories were untouched.
- Full default Windows suite: **incomplete**, exit `124` at the 900-second local bound after 31 completed
  passes. The personal-continuity restart test was active; no assertion failure had been reported. Phase
  and stack diagnostics do not establish a hang in that test or a common cause with historical incidents.
  No owned process survived cleanup; no full-suite or coverage pass is claimed. This run preceded the final
  denial-response mapping correction, which has separate focused, compatibility and launch verification.
- Final normal-launch verification: all three processes exited `0` in 9.90–37.97 seconds. Enabled profiles
  retain the same synthetic file ID through evaluation and SQLite reopen, now QUARANTINED with zero actions;
  reevaluation counts one. HTTP denials remain 401/403, direct Guardian denial and zero execute calls.
- Final touched Python files passed Ruff, Ruff formatting, Black and isort after the direct-hash guard.

## Retained limits and next work

DEV-SELFINC-001 / #67 remains OPEN. Complete static/secret scanning, all artifact types, declared-capability
accuracy, canonical policy convergence, approved publisher enrollment and a plugin loader that binds exact
artifacts are not complete. Verification is not successful incorporation: legacy learning/canary success
heuristics and general rollback completeness are unchanged and unverified here. Existing API-key caching
means cross-process rotation is not continuously observed; the restart/in-process rotation tests make narrower claims.
These checks are point-in-time, not an
atomic filesystem snapshot or a sandbox against concurrent external writers.

An earlier review follow-up did not complete. Publication source review now found no Critical or Important
finding in the bounded diff. A fresh combined run passed **151 tests** and all three launch profiles exited
`0` in 9.34–9.41 seconds. Control hashes use Git HEAD/LF bytes; source hashes use raw working-tree bytes.
Successful normal incorporation remains unverified: the unchanged planner emits `PlanAction`, while ethics
evaluation expects dictionaries. The normal-response regression fixtures ethics explicitly; positive dispatch
uses CoreIntegrator with a runner double. This pre-existing interface mismatch remains open under #67.
Native Linux, live CI/release signing, browser, physical keyboard, fresh installation and live-model checks
are unverified in this local slice. Existing signing enforcement and five-minute/290-second CI capability
limits are unchanged. Historical failures and unknown causes remain in the Development Issue Register.
DEV-SELFINC-002 / #42 startup ownership and broader synthetic telemetry remain separate P1 obligations;
P2 embedding migration and any alpha expansion are not authorized by these results.

Merge review reproduced a revoked-key encoding bypass (12 failing cases). Strict verification now requires
canonical 32-byte public keys in manifests and revocation entries; malformed entries fail closed.
Both backends and the adapter are covered: 52 focused / 163 combined tests passed; follow-up hashes are in the receipt.

The [Windows full-suite follow-up](WINDOWS_FULL_SUITE_COVERAGE.md) retains the 900-second incomplete
run above and diagnoses that local observation cutoff separately from a later, reproduced nested
coverage-file collision (DEV-CI-004). Its correction does not establish a personal-continuity hang
or resolve historical runtime incidents; final full-suite and CI results are recorded in its PR.
