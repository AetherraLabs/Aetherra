# A2 — Network redirect authorization contract

Status: **implemented and locally verified; publication and merged-main verification pending**. Updated: 2026-11-29.
Program: [Recovery, Integration and Cleanup](RECOVERY_INTEGRATION_AND_CLEANUP_PROGRAM.md), work package A.
Tracking: [DEV-NET-001](DEVELOPMENT_ISSUES.md#dev-net-001--network-redirect-authorization), audit AUD-A01.
Baseline: `87de32af96bc045e9d4624060bae4efa8174103c`, merged [PR #399](https://github.com/AetherraLabs/Aetherra/pull/399).
Implementation base: `600ba4ecfb0ee7526910351f6f6443c9f26ce5de`; uncommitted A2 overlay.
This correction does not expand alpha acceptance. Review, CI and merged-main verification govern closure.

## Observed boundary and cause

`Aetherra/security/net_policy.py` exposes `http_get` and `http_post`. At the baseline, both called
`is_domain_allowed` and `_guardian_allows_network` once, then invoked Requests with
its automatic redirect handling enabled. Redirect sends therefore had no Aetherra
policy/Guardian check. These interfaces are used by direct webhook delivery
(`Aetherra/core/webhook_manager.py:106`), federation discovery
(`Aetherra/hub/federation.py:103`) and announcements (`:138`). Webhooks can also
attempt a Kernel plugin route first; the direct fallback is the traced wrapper path,
not proof that every plugin named `net:http_post` has been qualified.

The fresh loopback probes used real Requests, Security and enforcing Guardian,
with an explicit outbound capability, allowed `localhost`, denied `127.0.0.1`,
and isolated state. GET/302 and POST/307 each reached the denied destination once
and returned HTTP 200. Each corrected probe exited 1 on the required zero-hit
assertion. This confirms the missing per-hop check on merged main; it does not
establish external exploitability. The initial POST fixture lacked a destination
handler and returned 501; that result is retained as incomplete, not a safety pass.

[Baseline receipt](evidence/network_redirect_baseline_2026-11-29.json) includes exact
commands, source hashes, original observations and the probe source. No raw private
conversation, production payload or credential appears in this evidence.

Existing network-policy, federation, webhook and SDK-egress regressions passed
106 tests in 31.98 seconds on the same source. They do not cover the missing
per-hop admission reproduced above.

The governed SDK path (`Aetherra/security/sdk_egress.py`) uses a separate fixed-origin
HTTPX transport contract. It rejects userinfo and checks the actual send endpoint.
Reuse its boundary principles; do not replace it or infer that this Requests defect
applies to that transport. The personal-continuity ranker and generation path remain
outside this change.

## Implemented invariants

1. Keep public wrapper signatures and `requests.Response | None` results. All
   transport sends, including redirects, must cross the existing Security and
   Guardian interfaces before any request bytes go to that destination.
2. Authorize the normalized URL that the transport will actually send. Require
   HTTP or HTTPS and a valid hostname/port; reject embedded credentials and malformed
   destinations. Use a hostname parser, not `netloc.split(":")`. The latter is a
   source-confirmed parsing concern, not a separately executed bypass reproduction.
3. Evaluate the network policy and a fresh Guardian intent for every hop using the
   actual next method and destination. Preserve deny, contain and require-approval
   as non-send outcomes. Do not reuse a one-shot approval from the prior request.
   Do not bypass failed or unavailable authorization to preserve redirect behavior.
4. Disable automatic redirects at the HTTP transport. Follow only a bounded,
   explicitly inspected chain. Resolve relative/scheme-relative Location values
   against the current response URL before validation. Bound: five redirects (at most six sends);
   loops and over-limit chains fail visibly without a further send.
5. Preserve documented method semantics: 301/302/303 may convert POST to GET;
   307/308 preserve it. Reauthorize the resulting method. Clear the body and its
   content headers on conversion; do not accidentally replay POST payloads.
6. Never forward Authorization, Cookie, Proxy-Authorization or custom sensitive
   headers across origins by copying a prior request wholesale. An allowed domain
   does not authorize disclosure of the previous request's payload. For the first
   correction, fail closed on cross-origin body-bearing or credential-bearing
   redirects; allow only separately authorized public GET redirects and safe
   same-origin redirects. Exercise header and payload behavior with synthetic data.
   Do not add broad .netrc, proxy or ambient-credential authority while following a hop.
7. Preserve TLS verification; deny HTTPS-to-HTTP downgrades. Reuse the caller's
   timeout within a bounded chain and document Requests' connect/read semantics.
   Do not claim a hard wall-clock bound for DNS or slowly delivered response bodies without proof.
8. Close intermediate responses on all paths. Denial, malformed Location, missing
   dependencies and transport errors return the existing failure result, not a
   fabricated successful response. Audit/log only fixed reason codes and bounded
   destination identity; omit full URLs, queries, headers, payloads and raw exceptions.

## DNS, proxies and limits

The existing policy is a **hostname policy**, not an IP/CIDR or resolved-address
firewall. Localhost is intentionally allowed in supported profiles. A second DNS
lookup after authorization is not pinning, and checking an address before Requests
resolves it again does not close a rebinding race. This contract therefore does not
claim DNS rebinding protection, private-address exclusion or OS-level egress control.

The focused implementation must document the resolver/proxy behavior it actually
uses and test hostname normalization consistently with the prepared URL. An
IP-pinning/TLS-SNI or proxy-policy change requires its own transport design and
verification; do not silently add an incomplete resolver check or globally disable
network safeguards. Until that review, restrict affected callers to trusted endpoints;
that restriction is an operating requirement, not a verified automatic mitigation.

## Verification required before closure

- Real loopback servers: denied redirected destination sees zero GET or POST hits;
  allowed relative/public redirects succeed and loops stop within the hop bound.
- Initial denial, denial on a later hop, Guardian deny/contain/approval-required and
  unavailable evidence all prevent the affected send. Keep real policy/audit code;
  replace only unavoidable external services.
- Cover 301/302/303/307/308, same-origin/cross-origin, method conversion, malformed
  schemes/ports/userinfo, HTTPS downgrade and missing/invalid Location.
- Confirm secrets and POST bodies never leak across origins or into logs. Check
  successful response/history compatibility and cleanup after failure.
- Exercise the actual direct-webhook and federation consumers; keep the separate
  SDK egress regression set. Do not label a Kernel queue receipt a network send.
- Run focused tests, relevant capability/continuity checks and CI under unchanged
  signing and five-minute capability limits. Retain the red baseline and failures.
- Review the implementation, then verify merged main before resolving DEV-NET-001.
  Stage 21, unresolved Temporal/checkpoint incidents and pending Trainer work remain
  separate. Local regression evidence is not a merged-main fix, safe external-deployment claim or new GO decision.

## Transport and compatibility decisions

`http_get` and `http_post` share one loop in `net_policy.py`. Each iteration validates
and prepares the actual Requests URL, applies Security policy, declares a fresh
Guardian intent with the actual method, and only then sends. Automatic redirects
are disabled. A small Session override also disables Requests' implicit
`Response.next` preparation when `allow_redirects=False`; only this loop reconstructs
requests. Terminal responses retain loaded content and redirect history. No new
network service, policy authority or provider path is introduced.

- Origin identity is normalized scheme, hostname and effective port. Userinfo,
  explicit Host overrides, control characters, non-HTTP schemes and invalid ports
  are rejected before send. Fragments are removed. Policy hostnames use the same
  UTS-46 IDNA normalization as Requests, including allowlist suffixes.
- POST 301/302/303 becomes GET with no JSON body or content framing headers;
  307/308 retains POST and its body. Every resulting method is reauthorized.
- Privacy is conservative and sticky for a whole chain: any body, query, cookie,
  or header outside `Accept`, `Accept-Encoding`, `Accept-Language`, `User-Agent`,
  `Connection` and `Cache-Control` prevents a cross-origin redirect. This includes
  federation credentials and custom headers even after POST-to-GET conversion.
  Same-origin cookies and explicit authorization remain supported. Redirect cookies
  are rebuilt from the response-updated jar; an explicit initial Cookie header
  cannot override a server rotation. A public GET
  can cross origins only after fresh admission and without a TLS downgrade.
- Connections are **direct**: `Session.trust_env=False` prevents implicit `.netrc`
  credentials and environment proxy use. Callers relying on ambient proxies must
  use a separately reviewed proxy contract; this wrapper does not provide one.
  `REQUESTS_CA_BUNDLE`, then `CURL_CA_BUNDLE`, remain usable CA trust paths;
  otherwise Requests' default trust is used. Certificate verification stays on.
- A missing optional network policy keeps existing profile/default rules. A
  present malformed, unreadable or invalid-schema policy denies instead of
  substituting defaults. Policy, capability and Guardian state are read again at
  every hop. Existing development/profile controls are not new authority.
- A finite positive caller timeout is one decreasing allowance across the chain.
  Each send receives the remaining allowance using Requests' connect/read timeout
  semantics. It is **not a hard total wall-clock deadline**: DNS resolution,
  per-address connection attempts and a slowly delivered body may exceed it.
- The wrapper owns each response before reading its body and closes intermediate
  responses on success, denial, ordinary failure and interruption. Ordinary
  failures return `None`; `KeyboardInterrupt` propagates after cleanup. A successful
  terminal `Response` remains caller-owned. Wrapper warnings and Guardian audit
  omit raw exceptions, URLs, queries, bodies and headers. This is not a claim about
  all consumer or third-party DEBUG logging; existing webhook output is separate.

## Local verification and operator commands

Final Windows verification: **4,675 passed, 49 skipped, five subtests passed**;
process exit 0, no owned survivors. The 69 redirect regressions, expanded 255-test
security selection, 170 capability passes (five skips, clean exit within 300 seconds),
and three real-storage/restart continuity tests passed. Style, repository security
scan and documentation checks passed. The security scan is a heuristic check;
its zero-high result does not establish comprehensive security coverage.

The first full run retained one test failure: its shared-ledger assertion included
a background federation GET between the tested request's correct POST/POST decisions.
Six deterministic interleaving regressions reproduced that attribution error.
Assertions now select the tested requester while retaining exact send, method, body,
history and target checks and confirming unrelated decisions remain present.
All 69 tests and the full rerun passed; no production change was required for this
correction. Independent review also caught and verified fixes for Unicode policy
matching and cookie rotation. Both full-run receipts remain in the evidence.


[Implementation receipt](evidence/network_redirect_verification_2026-11-29.json)
records immutable source hashes, commands, failures, final results and limits.
The loopback tests use real Requests, network policy, Guardian/capabilities,
audit and consumer code. Only synthetic transport is substituted for TLS, clock,
and interruption cases. No external endpoint, private payload or release key is
needed. Use a disposable test profile and the repository's test dependencies:

```powershell
python -m pytest -q -o addopts= tests/unit/test_network_redirect_authorization.py tests/unit/test_net_policy.py tests/unit/test_sdk_egress.py tests/unit/test_federation_manager.py tests/unit/test_federation_persistence.py tests/integration/test_webhook_manager_security.py tests/unit/test_guardian_approval.py tests/unit/test_guardian_containment.py tests/unit/test_guardian_preauthorization.py
python -m tools.ci_capabilities_diagnostics --output ../a2-capabilities -- tests/capabilities -q -o addopts=
python -m pytest -q -o addopts= tests/acceptance/test_personal_continuity.py
python -m pytest
python -m tools.python_quality
python -m tools.repo_security_scan
```

The diagnostic capability supervisor retains its five-minute deadline. Personal
continuity uses real storage, retrieval and restart with deterministic test-only
generation; no live-model, external TLS, browser, launch or production release
signing check is implied by this milestone. Historical audit failures, unresolved
Temporal/checkpoint causes and pending Trainer work remain separate.
