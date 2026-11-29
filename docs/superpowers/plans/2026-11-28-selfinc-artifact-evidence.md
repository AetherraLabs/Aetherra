# Self-Incorporation artifact evidence implementation plan

Goal: implement the next bounded P1 correction under DEV-SELFINC-001 / #67.
Architecture: retain SecurityGate, SafetyIndex, PolicyEngine, planner, CoreIntegrator,
and Guardian. Adapt existing HMAC/Ed25519 verifiers; never introduce a second signer
or use the approved release key for local artifact trust.
Spec: docs/RUNTIME_EVIDENCE_INTEGRITY_PLAN.md and the preserved #67 requirements.

## Contract and implementation choices

- Verification means current supported cryptographic evidence bound to the selected
  indexed artifact bytes. File location, unkeyed hashes and permissive helper success
  cannot establish verification. HMAC requires configured key material.
- Supported inputs: embedded .aether HMAC; sibling plugin.json or manifest.json with
  Ed25519 signature and exactly one code_files/code_hash binding. Ambiguous, missing, out-of-root,
  oversized or unsupported artifacts fail closed in strict mode. No new signature format.
- Keep verifier callers compatible with optional stronger per-call arguments.
- Effective strict mode includes explicit strict flag or strict/production trust mode.
  Missing or malformed capability policy is not an explicit grant. Reload current policy.
- Existing SQLite decisions are historical observations, not reusable authorization.
  Reevaluate explicit evaluation requests and eligible prior decisions before planning;
  do not enroll unevaluated files or automatically release quarantines through planning.
- Recheck strict artifact evidence before first mutation, each action and after async resolution. Preserve
  authentication, Guardian approval, exact scope, capabilities, ethics and rollback gates.
  Strict plugin dispatch is unsupported until a loader binds the verified artifact.
  This is point-in-time verification, not an atomic filesystem execution sandbox.
- Sanitize new denial records; retain opaque file ID and actionable remediation.

## Work and evidence

- [x] Capture 38 existing checkouts without changing their index or files.
- [x] Baseline on main 7c7e040: 54 existing tests pass; normal full-launch probe
  reproduces unsigned TRUSTED planning and zero reevaluations on the second request.
- [x] Add 23 regression cases and observe all 23 assertion failures against unchanged code.
- [x] Initial verifier/freshness correction: 23 cases pass.
- [x] Add edge and real-process restart cases; 40 focused cases pass after recorded failures.
- [x] Independent review identified gaps; all addressed with regressions.
  Publication source review found no blockers; broader incorporation limits remain.
- [x] Run existing Self-Incorporation/Guardian/signing regressions, full Windows capabilities
  under unchanged 290-second supervisor and normal-launch probe with fresh offline profiles.
- [x] Run the repository-default suite under a bounded Windows process supervisor;
  retain the 900-second incomplete run (31 passes), with phases/stacks and no owned survivors.
- [x] Run fixed-baseline Python quality, documentation consistency and touched Markdown.
- [x] Record exact commands/source hashes/results in a focused report and permanent register.
- [x] Recheck preservation. Leave publication and issue disposition to the next review task.

## Review focus and retained limits

Check empty/malformed signatures and code bindings; unavailable crypto or configured key;
policy changes and revocation; SQLite restart/legacy rows; mutation after planning;
quarantine release authority; compatibility of existing non-strict callers.

This slice does not complete #67's complete static/secret scanning or every artifact type.
It does not correct DEV-SELFINC-002 startup ownership, redesign capability namespaces,
change embedding storage, grant integration permissions or expand alpha acceptance.
Historical unknown shutdown causes and the prior incomplete default Windows suite remain.
Five-minute CI capability timeout, 290-second diagnostics, Guardian and signing stay enforced.
