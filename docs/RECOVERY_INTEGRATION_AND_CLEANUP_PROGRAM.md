# Aetherra Recovery, Integration and Cleanup Program

Adopted: **2026-11-29**. Status: **active engineering program**.
A1 plugin verification has merged; its separate pending documentation closeout remains outside A3.
A2 per-hop redirect authorization merged in [PR #400](https://github.com/AetherraLabs/Aetherra/pull/400); main `1060b5a3` is verified, with production signing and release `0.5.0-beta.32` passed.
A3 now addresses requested standalone dry-run setup refusal; broader AUD-I08 remains open. The separate pending A1 documentation closeout and Trainer files remain preserved.
Owner: Aetherra runtime, Security/Guardian, Memory, interface, release and architecture maintainers.

This is the canonical coordination program for the approved recovery, evidence-integrity, integration and safe-reduction
sequence. It brings the [Runtime Evidence Integrity plan](RUNTIME_EVIDENCE_INTEGRITY_PLAN.md) (PR
[#384](https://github.com/AetherraLabs/Aetherra/pull/384)) and [File Provenance and Safe Reduction
plan](RUNTIME_FILE_PROVENANCE_AND_REDUCTION_PLAN.md) (PR [#385](https://github.com/AetherraLabs/Aetherra/pull/385),
issue [#386](https://github.com/AetherraLabs/Aetherra/issues/386)) together as retained technical inputs. Their historical
requirements, evidence and scoped acceptance conditions remain in force. This program coordinates delivery; it does not
replace the [Master Roadmap](MASTER_ROADMAP.md), [Development Issue Register](DEVELOPMENT_ISSUES.md), or individual
system authority contracts.

**Stage 21 — Supervised Internal Alpha remains active.** No new production, unattended-operation, mutation or readiness
approval follows. A separate [readiness decision](ALPHA_READINESS_DECISION.md) is required to change that boundary.
No arbitrary deadlines or official roadmap-stage changes are introduced.

## 1. Revision-bound baseline and protected behavior

The 2026-11-29 audit evaluated committed source `d4abb43c1dde8a37aa59c4f7cc7c1f4a808424b6` (`0.5.0-beta.30`), plus a
separately identified pending Trainer overlay. GitHub main was rechecked at program start and matched that commit.
Reconcile the execution-time upstream revision again for each implementation milestone; this is not a permanent claim
that main will remain unchanged.

| Audit measure | Baseline and limitation |
| --- | --- |
| System groups | 44 discovered and evaluated at their inspected boundaries; no assertion that all modules were deeply reviewed |
| Findings | 49: 30 confirmed defects, 12 design decisions, seven investigations |
| File coverage | 2,121 hashed entries: 2,117 tracked and four untracked files |
| Deep-review queue | 1,719 inventory-only files, including 1,152 Python files |
| Unallocated residuals | 336 files; this set overlaps the inventory-only queue and must not be added to it as a separate total |
| Fresh audit tests | 1,042 selected pytest passes; seven wildcard-bind failures imposed by the loopback-only audit restriction |
| Prior full suite | One failed, 4,587 passed, 49 skipped and five subtests passed; historical Temporal stale-monitor failure remains unresolved |

The immutable audit package is retained outside application source at
`D:/Aetherra Labs/audits/2026-11-29-repository`. Its `README.md` indexes the 44 reports, 49 findings, raw receipts,
`inventory/file-system-map.csv`, continuation lists and `evidence/artifact-manifest.json`. The committed source archive's
SHA-256 is `dc2106d7e2baaf13ed428916d0b4a9cc2d32dad6f193b9d63cd8cb49b8472761`.
This is an operator archive locator, not a public URL or a guarantee that every contributor has the artifact locally.
A milestone must retain the specific source-bound evidence it uses in reviewable repository documentation/receipts.

“Confirmed” distinguishes direct execution reproductions from source-confirmed contract mismatches. A passing probe
that reproduces a defect is not a functional pass. Seven audit-policy failures remain failed checks; the new program
must not weaken their assertions or broadly relax safety policy to obtain a green dashboard.

Protect these established regression boundaries:

- **Startup/lifecycle:** the actual full launcher started registry, Kernel, Engine and Hub and stopped in the tested
  headless profile. The audit invoked `AetherraOSLauncher.launch_full_os()` programmatically with `gui_enabled=False`;
  it did not prove the launcher CLI argument parser or physical keyboard shutdown.
- **Personal continuity:** real SQLite, pinned local MiniLM, bounded evidence selection and Engine/Hub replies survived
  a process restart with empty chat history. Competing facts, paraphrases, unknown details, missing facts and separate
  storage profiles were checked. Generation was a deterministic test-only responder, not a live-model pass. Directory
  separation proves storage isolation, not authenticated account isolation.
- **Governance/observation:** Guardian, Security, Homeostasis/Maintenance, checkpoints, Temporal history and Observatory
  backend have meaningful executable contract evidence. That is not complete end-to-end or autonomous acceptance.

Use the existing [personal continuity](PERSONAL_CONTINUITY.md), [checkpoint
authority](AETHERRA_CONSCIOUSNESS_SYSTEM.md#phase-c2a-observer-checkpoints),
[Temporal history](TEMPORAL_HISTORY.md), system documents and issue register as regression/authority inputs. If a referenced
capability is outside an implementation's scope, state that limit rather than assuming its tests prove the whole system.

## 2. Delivery milestones

These letters are program work packages, not replacement roadmap stages. Their exit conditions apply only to the
supported entry points/profile actually verified. Independently reviewable fixes can proceed in the lanes below; the
entire deep-file audit is not a prerequisite for urgent security containment.

### A — Close executable security bypasses

Release-blocking for the affected capabilities: pre-import plugin verification (AUD-I09), redirect authorization
(AUD-A01), standalone dry-run fail-open behavior (AUD-I08), callable Coding mutation authority (AUD-I11). Investigate
container distribution signing scope (AUD-A12) and coordinate publisher ownership (AUD-A13). Keep affected untrusted
plugin, external-request and mutation paths disabled or restricted to proven-safe boundaries until their controls are
verified; this requirement is not a claim that every affected route has already been disabled.

**Exit:** unauthorized imports, denied redirect hops and denied mutations produce no effects; Guardian, Security,
approvals and signing remain enforced. A signature alone does not enroll a publisher or confer action authority.

**First focused task — A1:** strict plugin loading must consume data-only adjacent signed metadata and bind the exact
source bytes before import, constructor hooks or isolated-worker reconstruction. Reuse existing Ed25519 verification,
Guardian and signed audit interfaces. Require one bound code file under the existing single-file artifact contract;
strict mode must not fall back to a different importable package. Recheck current artifact/revocation evidence before
execution. Preserve explicitly non-strict legacy development behavior as such, without treating it as secure production
verification. Missing/invalid metadata, missing verifier dependencies, tampering, denied load/execute and reload must be
covered. Track the focused correction as `DEV-PLUGIN-001` in the [register](DEVELOPMENT_ISSUES.md); related #67 remains
separate Self-Incorporation authority work.

**Next focused security task — A3:** [standalone dry-run startup safety](STANDALONE_DRY_RUN_SAFETY.md)
(AUD-I08 / [DEV-SAFETY-001](DEVELOPMENT_ISSUES.md#dev-safety-001--standalone-safety-envelope)).
Requested dry-run setup must fail before bus/adapters/core startup and never select
live capabilities. Preserve successful dry-run, observe/disabled and explicit live
selection semantics without adding authority. The wider unmeasured verification and
rollback claims remain unresolved; this startup slice cannot close all of AUD-I08.
Callable Coding authority (AUD-I11) and the pending Trainer correction stay separate.
Local A3 checks pass; the full Windows suite retains one independently reproduced
main discovery defect, [DEV-SELFINC-003 / #44](DEVELOPMENT_ISSUES.md#dev-selfinc-003--discovery-ignore-substring).
A neutral-path rerun is containment evidence, not closure or a full-suite pass.

### B — Eliminate false operational success

Reconcile/review the pending Trainer unsupported-state correction (AUD-I12), then canonical agent completion
(AUD-I18), queue admission as execution (AUD-I07), alternate script simulation (AUD-I06) and catalog rollback reporting
(AUD-R02). Preserve requested, authorized, queued, executed, verified, failed and unsupported as distinct lifecycle
facts. Reuse existing receipts/audit infrastructure; do not create a competing execution authority.

**Exit:** successfully executed means an actual executor result exists. Queue acceptance, simulation, a catalog update
or a proposal cannot supply that receipt. Real execution without independent outcome verification remains distinguishable
from verified completion.

### C — Repair durability and recovery truthfulness

Fix legacy persisted-memory durability (AUD-I14), authoritative Memory receipts (AUD-M01), canary health schema
(AUD-A07), advice-only correction counts (AUD-A04) and unapplied night optimizations (AUD-A11). Reconcile unavailable
introspection data and estimated compression timing (AUD-I17, AUD-R05) with measured-value provenance.

**Exit:** durable means persisted, healthy means measured with source/freshness, applied means an action occurred and
verified means the expected result was observed. Secondary state must not imply authoritative success after a failed
commit. A better receipt does not explain an earlier unknown delay.

### D — Repair Memory interfaces before algorithm redesign

Repair real-core STORM recall (AUD-M04) and explicitly bounded/default semantics (AUD-M05) first. Then decide/prove QFAC
codec/durability (AUD-M03), Concept Clustering semantics (AUD-M06), alternate Memory/bridge contracts (AUD-M12/M13) and
semantic resonance (AUD-M09). Preserve the working personal-continuity ranker.

**Exit:** enabled retrieval uses compatible real records, reports actual errors, preserves stored data and passes relevant
semantic-quality tests. Replace hash-seeded mock vectors only after interface/persistence contracts pass, with an explicit
local-model contract, versioned migration and rollback. Checkpoint retention is not temporal-history retention; the
existing Memory authority remains the owner.

### E — Complete supported subsystem integration

Correct Observatory port handoff (AUD-I04), provider settings (AUD-I02), persona/Engine response provenance (AUD-I03),
reflection imports (AUD-I16), Coding plan handoff (AUD-I10), night CLI/timezone behavior (AUD-A09/A10) and missing or
unsupported services (AUD-I13/I15). Investigate optional lifecycle/topology and research paths before activation.
Review Maintenance's proposal-to-execution boundary (AUD-A06) separately; no new action authority is implied by a diagram.

**Exit:** supported entry points reach their actual backends; unavailable/optional/simulated capabilities are unmistakable.
Any broadened Maintenance journey needs explicit proposal, Guardian approval, Security enforcement, execution, observed
verification and learning links, with denial tests. Retiring an optional path requires the same provenance proof as F.

### F — Deep file-level audit and repository reduction

Continue [#386](https://github.com/AetherraLabs/Aetherra/issues/386) using the retained provenance plan. Re-enumerate the
current tree and inspect the baseline's 1,719 inventory-only and overlapping 336 unallocated files. Reconcile static,
dynamic, plugin, resource, signed-script, CLI, build, package and CI references; identify a canonical owner per capability.
Unobserved or disabled does not mean unused. Uncertain files remain protected.

**Exit:** retained active files have a justified consumer/contract; removed files have exact-path disposition, owner review,
regression evidence and rollback/archive pointers. Archive/delete only proven duplicates, obsolete paths or generated
artifacts in small reversible PRs. This program is not blanket deletion approval or a file-count reduction target.

### G — End-to-end qualification and closeout

Repeat actual normal-launch/API/Memory/restart/shutdown journeys. Add authorized real-provider, browser/keyboard,
fresh-install and packaging verification. Reconcile runtime incidents and CI results against their own historical evidence;
include release/metadata/coverage/documentation qualifications (AUD-R01/R03/R04).

**Exit:** each system's status derives from executed evidence at a named revision/profile and explicit limits. Preserve
unexplained Temporal, checkpoint, Homeostasis and CI records until their closure criteria pass. Official alpha acceptance
changes only through a separate readiness review, not a successful test rerun or program completion label.

## 3. Controlled parallel lanes and branch coordination

| Lane | First PR-sized task | Boundary |
| --- | --- | --- |
| Security | A1 pre-import manifest/signature verification | Merged implementation; separate pending documentation closeout preserved |
| Network Security | [A2 redirect authorization contract](NETWORK_REDIRECT_AUTHORIZATION_CONTRACT.md) | Merged #400; clean main and signed CI verified; original GET/302 and POST/307 failures retained, DNS limits explicit |
| Security/Consciousness | A3 requested dry-run startup refusal | Separate standalone runner; AUD-I08 rollback/verification remainder stays open |
| Execution Integrity | Reconcile, review and verify Trainer's truthful unsupported state | Preserve all 18 pending files; merge/publication requires its own reviewed evidence |
| Execution Integrity | Canonical agent completion and queue-admission receipts | Separate from Trainer/security patches; real executor receipts or explicit unsupported |
| Architecture | Read-only file inventory and dependency tracing | Parallel and non-destructive; do not authorize cleanup from inventory absence |

Canary health and authoritative Memory receipts follow the initial security/execution-integrity fixes. Other workstreams
need not wait for every file to be deeply audited, but must respect shared interfaces and review dependencies.

At adoption, the pending Trainer branch `codex/p1-trainer-evidence` contains **14 tracked modifications and four untracked
files** at the audit base. Those bytes are not a completed committed fix. Plugin work is isolated on
`codex/security-plugin-preimport`; no Trainer files are carried into it. Compare pending file hashes, staged/unstaged
state, existing worktrees and upstream before integrating either branch. Keep all unrelated changes intact.

## 4. Finding disposition and ownership

This is a coordination index, not a second issue lifecycle or a resolution register. The permanent
[Development Issue Register](DEVELOPMENT_ISSUES.md) owns defect identity, evidence, unknown causes and closure. These
49 audit IDs are retained for traceability. Do not open 49 duplicates. Before a new record or GitHub issue, search existing
requirements and identifiers, then extend an appropriate scope or explicitly record why a distinct defect is necessary.

The table's dispositions are planned work or explicit present limits, **not approved risk acceptance, formal DEFERRED
status or resolution**. Decisions remain decisions; investigation does not presume a fix. “Related” links preserve
historical requirements without asserting the same cause. Unmapped means ownership exists here but exact permanent
record/issue reconciliation is still outstanding, and must occur before that delivery's publication/closure.

| Audit ID | Finding / evidence class | Primary milestone and owner | Planned disposition | Permanent record / GitHub mapping |
| --- | --- | --- | --- | --- |
| AUD-A01 | Redirects bypass destination network policy (defect: reproduced) | A — Security/Network | Merged #400; clean main and signing verified, original failures and hostname-policy limits retained | [DEV-NET-001](DEVELOPMENT_ISSUES.md#dev-net-001--network-redirect-authorization); retained merged-main failure and [A2 contract](NETWORK_REDIRECT_AUTHORIZATION_CONTRACT.md); no duplicate GitHub issue created |
| AUD-A02 | Effective isolation and profile guarantees need qualification (design decision) | A — Security/Runtime | Decide and document effective profile/isolation contract | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-A03 | Approval actor is not an authenticated principal (design decision) | A — Guardian/Hub | Retain explicit single-operator limitation; decide principal binding before shared-account use | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-A04 | Advice-only correction can be counted as fixed (defect: source-confirmed) | C — Homeostasis | Fix advice-only correction accounting | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-A05 | Optional ethical and cluster surfaces contain simulations (investigation) | E — Homeostasis/Architecture | Investigate optional simulations and actual activation; disposition after trace | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-A06 | Maintenance bridge stops at review proposals (design decision) | E — Maintenance/Guardian | Retain observe/propose-only boundary; separately decide any approved execution adapter | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-A07 | Canary health schema mismatch substitutes healthy evidence (defect: source-confirmed) | C — Self-Incorporation/Homeostasis | Fix real health producer/consumer schema and missing/stale evidence handling | Related [DEV-SELFINC-001](DEVELOPMENT_ISSUES.md#dev-selfinc-001--verification-and-planning-trust) / [#67](https://github.com/AetherraLabs/Aetherra/issues/67); exact canary-health tracking not yet mapped |
| AUD-A08 | Proposal-to-approval scope binding needs proof (investigation) | A — Guardian/Self-Improvement | Investigate immutable proposal-to-approval scope binding | Related [DEV-SELFINC-001](DEVELOPMENT_ISSUES.md#dev-selfinc-001--verification-and-planning-trust) / [#67](https://github.com/AetherraLabs/Aetherra/issues/67); exact proposal-binding investigation not yet mapped |
| AUD-A09 | Standalone night CLI imports missing Memory module (defect: source-confirmed) | E — Runtime/Memory | Fix supported standalone night CLI dependency, or retire only after proof | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-A10 | Invalid timezone silently becomes UTC (defect: source-confirmed) | E — Kernel/Runtime | Fix invalid-timezone fail-open scheduling | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-A11 | Dormant night processor counts unapplied optimizations (defect: source-confirmed) | C — Self-Incorporation | Fix unapplied night optimization counts | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-A12 | Container publisher differs from signed package policy (design decision) | A — Release/Security | Investigate and decide signed-distribution scope; retain enforced package signing | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-A13 | Overlapping release publishers need a single asset contract (investigation) | A — Release/CI | Investigate publisher ownership and artifact/notes ordering | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-I01 | Confidence is heuristic, not measured calibration (design decision) | B — Engine/Observability | Decide heuristic-confidence labeling and prevent measured-quality claims | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-I02 | Default model entries overwrite explicit model configuration (defect: source-confirmed) | E — Providers/Engine | Fix explicit model configuration being overwritten | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-I03 | Persona chat and Engine chat have separate generation paths (design decision) | E — Lyrixa/Engine/Hub | Decide supported route contract and expose response/fallback provenance | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-I04 | GUI proxy does not follow launcher-selected Hub port (defect: source-confirmed) | E — Runtime UI/Hub | Fix observed Hub URL handoff to Observatory | Related [DEV-OBS-001](DEVELOPMENT_ISSUES.md#dev-obs-001--aggregate-observatory-status) / [#372](https://github.com/AetherraLabs/Aetherra/issues/372); proxy-port defect is not closure of aggregate/prior-session status |
| AUD-I05 | Deployment topology and per-process state need explicit qualification (investigation) | E — Runtime/Hub | Investigate supported registry/topology ownership | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-I06 | Alternate script API records simulated work as completed (defect: source-confirmed) | B — API/Aether Script | Fix simulated script jobs being reported completed | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-I07 | Agent executor claims execution after queue admission (defect: source-confirmed) | B — Agent/Kernel | Fix admission-versus-execution receipts | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-I08 | Standalone safety envelope overstates reversibility and fails open from dry-run setup (defect: reproduced at startup boundary) | A — Security/Consciousness | A3 fixes startup fail-open locally; actual verification/rollback remains open | [DEV-SAFETY-001](DEVELOPMENT_ISSUES.md#dev-safety-001--standalone-safety-envelope), [contract and evidence](STANDALONE_DRY_RUN_SAFETY.md); no duplicate GitHub issue created |
| AUD-I09 | Strict plugin signing is conditional and occurs after module import (defect: reproduced) | A — Security/Plugins | Local correction: verified bytes before import/worker reconstruction; review and CI remain required | `DEV-PLUGIN-001` in the [register](DEVELOPMENT_ISSUES.md); related authority coordination [#67](https://github.com/AetherraLabs/Aetherra/issues/67), not the same Self-Incorporation defect |
| AUD-I10 | CLI plan cannot feed a later generate invocation (defect: source-confirmed) | E — Coding | Fix supported plan/generate handoff across processes | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-I11 | Coding callable mutation path does not enforce its declared authority contract (defect: source-confirmed) | A — Coding/Guardian | Fix callable mutation authority enforcement | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-I12 | Committed Trainer fabricates completion and evaluation results (defect: source-confirmed) | B — Trainer/Hub | Reconcile and review the pending truthful unsupported-state correction | Pending Trainer overlay and its proposed register entry remain outside this branch; exact committed DEV/GitHub mapping must be reconciled before publication |
| AUD-I13 | Launcher adaptive behavior dependency is absent (defect: source-confirmed) | E — Runtime/Architecture | Fix honest unavailable status; decide implementation versus retirement | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-I14 | Legacy persistent memory suppresses durable-save failure (defect: source-confirmed) | C — Memory/Intelligence | Fix false durable-save receipts in legacy persistence | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-I15 | Voice and legacy desktop remain scaffolds (design decision) | E — Lyrixa/UI | Retain explicit unsupported voice/desktop limits; decide supported backend before implementation | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-I16 | Legacy reflection imports reference missing relocated siblings (defect: source-confirmed) | E — Reflection/Architecture | Fix supported canonical imports, or retire after dependency proof | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-I17 | Introspection zeros mix unavailable and measured data (design decision) | C — Reflection/Observability | Decide unavailable-versus-measured-zero telemetry contract | Related [DEV-OBS-001](DEVELOPMENT_ISSUES.md#dev-obs-001--aggregate-observatory-status) / [#372](https://github.com/AetherraLabs/Aetherra/issues/372); exact introspection telemetry tracking not yet mapped |
| AUD-I18 | Canonical Engine agent orchestrator fabricates task completion (defect: reproduced) | B — Engine/Agents | Fix canonical fabricated task completion | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-M01 | Advanced remember ignores failed authoritative receipt (defect: source-confirmed) | C — Memory | Fix authoritative core-write receipt handling before secondary writes | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-M02 | Memory profile separation is storage isolation (design decision) | E — Memory/Security | Retain local storage-isolation limit; decide authenticated ownership before shared-store use | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-M03 | QFAC prototype codec and store do not prove durability (design decision) | D — Memory/QFAC | Decide supported codec/durability contract and prove actual stored-byte recovery | Related [DEV-QFAC-001](DEVELOPMENT_ISSUES.md#dev-qfac-001--validator-metric-provenance) / [#389](https://github.com/AetherraLabs/Aetherra/issues/389); codec/durability is not the corrected validator-metrics defect |
| AUD-M04 | Pure STORM cannot consume real core recall contract (defect: reproduced) | D — Memory/STORM | Fix real-core recall interface and typed candidate adaptation | Related [DEV-STORM-001](DEVELOPMENT_ISSUES.md#dev-storm-001--skipped-persistence-lifecycle-check) / [#374](https://github.com/AetherraLabs/Aetherra/issues/374); historical empty-recall cause is not established by this new contract reproduction |
| AUD-M05 | STORM defaults disagree with operator documentation (defect: source-confirmed) | D — Memory/STORM | Fix documented/default rollout inconsistency under an explicit bounded policy | Related [DEV-STORM-001](DEVELOPMENT_ISSUES.md#dev-storm-001--skipped-persistence-lifecycle-check) / [#374](https://github.com/AetherraLabs/Aetherra/issues/374); default-policy finding needs its own scoped disposition |
| AUD-M06 | Concept algorithms do not establish semantic contradiction (design decision) | D — Memory/Concepts | Decide semantic-quality and two-record contradiction contract before algorithm change | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-M07 | Checkpoint delay causes remain open (investigation) | G — Runtime/Memory | Investigate original checkpoint causes; preserve narrower established corrections | [ALPHA-CKPT-001](DEVELOPMENT_ISSUES.md#alpha-ckpt-001--checkpoint-stop-delay) / [#369](https://github.com/AetherraLabs/Aetherra/issues/369) and [DEV-CKPT-001](DEVELOPMENT_ISSUES.md#dev-ckpt-001--extended-run-observer-and-checkpoint-progress-gap) / [#370](https://github.com/AetherraLabs/Aetherra/issues/370) |
| AUD-M08 | Historical Temporal stale-monitor failure remains unexplained (investigation) | G — Temporal/CI | Investigate retained stale-monitor failure; no closure from targeted passes | Historical failed full-suite receipt in the audit; exact DEV/GitHub mapping not yet established. Do not assign DEV-CI-001 or DEV-CI-004 merely because the failure occurred in pytest |
| AUD-M09 | Semantic resonance is unstable and ignores values (defect: source-confirmed) | D — Consciousness | Fix unstable/unsupported semantic-resonance evidence | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-M10 | Workspace consumer lifecycle not demonstrated (investigation) | E — Consciousness/Runtime | Investigate Workspace consumer lifecycle and intended supported ownership | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-M11 | Cosmic compatibility import points to absent module (defect: source-confirmed) | E — Consciousness/Architecture | Fix retained cosmic import contract, or retire only after proof | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-M12 | Alternate quantum Memory imports and base contract fail (defect: source-confirmed) | D — Memory/Architecture | Fix or disposition alternate quantum Memory contract before use | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-M13 | Alternate root quantum bridge violates caller protocol (defect: source-confirmed) | D — Memory/Quantum | Fix or disposition bridge protocol after AUD-M12; no hardware claim | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-R01 | Version and installation metadata conflict (defect: reproduced) | G — Packaging/Runtime | Fix version/installation metadata with built-artifact evidence | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-R02 | Module catalog rollback implies actual restoration (defect: source-confirmed) | B — Runtime/HMR | Fix catalog-only rollback success reporting | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-R03 | Coverage metric measures only selected domains (design decision) | G — CI/Quality | Retain explicit coverage denominator and decide missing subsystem checks without lowering gates | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-R04 | Current-state documentation lags implementation (defect: source-confirmed) | G — Documentation/Runtime | Fix current-state pointers while preserving historical receipts and stages | Not yet mapped; deduplicate against the register and GitHub before publication |
| AUD-R05 | Compression timings are estimates stored as measurements (defect: source-confirmed) | C — Filesystem/Observability | Fix estimated compression timings presented as measurements | Not yet mapped; deduplicate against the register and GitHub before publication |

The exact affected paths, source anchors, audit evidence levels and initial acceptance criteria remain in the retained
49-finding audit backlog. Each implementation must carry its relevant proof forward, not copy a broad “confirmed” label
as an execution claim. AUD-R01's CLI version is observed but built-package precedence remains unverified. AUD-I12's
committed fabrication and pending correction are distinct source states.

Existing investigations remain independently governed, including [DEV-AUDIT-001 /
#371](https://github.com/AetherraLabs/Aetherra/issues/371),
[DEV-HOMEOSTASIS-001 / #373](https://github.com/AetherraLabs/Aetherra/issues/373),
[DEV-CI-001 / #381](https://github.com/AetherraLabs/Aetherra/issues/381),
[DEV-CI-002 / #382](https://github.com/AetherraLabs/Aetherra/issues/382), DEV-CI-003 and DEV-CI-004.
DEV-SELFINC-002 / [#42](https://github.com/AetherraLabs/Aetherra/issues/42) retains startup ownership/opt-in requirements
and its distinct shutdown evidence. No current program row closes them or assigns a shared cause. The historical
Temporal stale-monitor assertion does not become the nested-coverage collision just because both occurred in a full suite.

## 5. Universal implementation acceptance contract

1. Pin the exact source revision, effective profile and affected real entry point; distinguish committed source from
   pending overlays and test doubles.
2. Preserve original failing evidence and reproduce the affected boundary where feasible. Label static evidence,
   controlled reproductions, isolated tests and real journeys separately.
3. Change the smallest necessary boundary. Preserve Guardian, Security, signing, approvals, existing Memory authority,
   the five-minute capability timeout and unrelated staged/unstaged work.
4. Verify allowed and denied behavior. Include missing dependencies, malformed/unavailable evidence, failures,
   cancellation and restart where relevant. Successful output alone does not establish execution or durability.
5. Run focused tests and applicable integration/CI checks. Record commands, source hashes, actual exits, skips,
   timeouts and unverified platforms. A fallback does not count as a live-model pass.
6. Update the canonical system document and permanent issue record. Preserve historical receipts, unknown causes,
   original failed assertions and the alpha acceptance boundary; use opaque IDs rather than private conversations in logs.
7. Close only when the scoped evidence-based acceptance conditions and required review pass. Publication, signing,
   deployment and readiness claims each need their own relevant proof.

## 6. Program success and review

Success is trustworthy operation, not a deletion count or a zero-defect dashboard. Aetherra remains the persistent
cognitive system and Lyrixa her user-facing persona. The normal launcher, Memory and Hub must preserve their demonstrated
continuity. Every success needs actual execution evidence, durability needs persistence, and health/safety measurements
need real sources and freshness. Optional/simulated components remain identifiable; retained files have owners and
consumers; unsupported paths fail visibly. Security, Guardian and signed-audit authority stay enforced.

At each milestone review, record completed scope, still-unmapped findings, unresolved incidents, unchanged limits and
next focused task. Retain the five disposition choices: fix, retain with explicit limitation, defer with required review,
investigate further, or retire after proof. No capability is promoted by documentation size, a passing rerun or the number
of files removed.
