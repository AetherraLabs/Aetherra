# Plugin pre-import verification implementation plan

> For agentic workers: execute this focused plan using superpowers:executing-plans; preserve the approved consolidated program and pending Trainer checkout.

**Goal:** Close AUD-I09 before any strict-mode plugin source executes, including isolated-worker reconstruction.

**Architecture:** Keep PluginManager, Guardian, Security Ed25519 verification, revocations and signed audit interfaces. Require a data-only adjacent plugin.json or manifest.json with exactly one code_files entry and a matching SHA-256. Execute the same captured bytes verified by Security; do not import a package fallback in strict mode. Recheck evidence and loaded-artifact identity before execution/reload; reject unsigned cached objects if strict policy is enabled later.

**Tech stack:** Python, existing plugin signing and multiprocessing spawn, pytest and real synthetic Ed25519 fixtures.

**Spec:** [Approved consolidated program](../../RECOVERY_INTEGRATION_AND_CLEANUP_PROGRAM.md), Milestone A; audit AUD-I09. User approved adopting the program and beginning plugin verification on 2026-11-29.

## Global constraints

- Source base/main d4abb43c1dde8a37aa59c4f7cc7c1f4a808424b6, isolated branch; keep 18 Trainer edits in their original checkout.
- Preserve Guardian decisions, containment, capability grants, signed audit and release signing.
- Keep the five-minute capability timeout and supervised Stage 21 boundary.
- Do not alter history, merge workstreams, create a new signing authority, train models or delete files.
- Strict single-file binding matches existing Self-Incorporation verification. Multi-file aggregate hashes do not prove individual source identity; reject instead of weakening evidence.
- Cryptographic integrity/revocation does not grant publisher approval or OS confinement. Non-strict development loading remains explicit legacy behavior.

## Review focus

- Missing, malformed, ambiguous, revoked or unavailable signature verification: no source/import/constructor marker.
- Package/sys.modules fallback and force reload: cannot bypass strict bound-source loading.
- Changed source/manifest after loading, or policy turned strict: no stale or unverified execution.
- File change between check and import/process-worker reconstruction: only captured verified bytes execute.
- Guardian denial, containment and safe mode: no new automatic-load effects before execution denial; signed allowed fixture succeeds with real worker.

## Task 1: Provenance and regression boundary

Files: new tests/unit/test_plugin_preimport_verification.py; existing plugin-manager and sandbox tests; canonical program docs.

- [x] Record unchanged baseline and current main; run existing plugin/signing/sandbox tests.
- [x] Create real marker plugins and actual signed manifests under isolated policies. Missing/invalid/content-mismatched evidence must return false, set disabled and leave no import/constructor/execution marker; verify denied Guardian and safe mode.
- [x] Run regressions before implementation; retain actual failures as evidence.

## Task 2: Verified source at every import boundary

Files: Aetherra/security/plugin_signing.py; Aetherra/aetherra_core/plugins/plugin_manager.py; Aetherra/security/sandbox.py.

Interfaces: Security loads a verified immutable single-file source receipt using existing verify_plugin_signature(strict=True, base_dir=...). PluginManager retains that receipt and passes bytes into an optional IsolatedCallSpec source field, preserving existing callers.

- [x] Add strict data-only manifest/file validation and fail closed if verification cannot run.
- [x] Load/instantiate only captured verified source after existing Guardian load admission; remove cached strict fallback routes.
- [x] Revalidate source/manifest and revocation before execution; require loaded receipt match. Preserve allowed dev loading.
- [x] Supply captured source to actual isolated worker, never reread its pathname for strict execution.
- [x] Run regression file and existing plugin/signing/sandbox/Guardian suites; add race/cached/revocation/worker checks that expose real marker effects.

## Task 3: Evidence, documentation and review

Files: docs/AETHERRA_PLUGIN_SYSTEM.md; docs/DEVELOPMENT_ISSUES.md; docs/evidence/plugin_preimport_verification_2026-11-29.json.

- [x] Record DEV-PLUGIN-001, exact baseline/failure/correction/limitations, related #67 without conflating the Self-Incorporation lifecycle.
- [x] Document strict manifest format, single-file scope, same-byte worker and unsafe-override/non-strict limits.
- [x] Run focused tests, continuity and relevant integration checks; full suite where practical with failures retained. Keep CI/live release unverified until actually run.
- [x] Independent diff review, source/control preservation checks, and exact results. Leave implementation ready for focused commit/PR review; no unrelated staging or automatic publication.


## Execution record — 2026-11-29

Completed locally in the isolated `codex/security-plugin-preimport` worktree from the stated base.
The receipt in `docs/evidence/plugin_preimport_verification_2026-11-29.json` retains red/green
results, review corrections and exact final commands. No commit, push or remote CI has run.
A new full Windows suite, fresh installation and live-model/browser qualification are outside
this focused verification; the earlier full-suite failure remains unresolved.

Review widened the same-manager boundary to chain dispatch and lifecycle hooks because they
could invoke cached/revoked code without the new checks. Regressions also protect module
registration cleanup, dynamic property admission, thread lookup budgets, original-instance
cleanup and truthful absence-of-hook receipts. No alternate manager, persistence authority or
publisher trust policy was introduced. The existing fixed quality baseline required formatting
edited files and making legacy fallback definitions reachable; the baseline itself is unchanged.

Independent final static review found no remaining blockers within this boundary. It did not
qualify transitive imports, other managers, general concurrent lifecycle behavior or OS isolation.
DEV-PLUGIN-001 remains INVESTIGATING until focused publication, CI and merged-main review.


Pre-publication review added four regression cases for module attribute hooks during
revocation/containment disposal. Manager-owned registration names remove that last dynamic
lookup; the expanded suite passes 213 tests. The separate review receipt preserves this
correction and subsequent publication/full-suite outcomes without replacing original evidence.
