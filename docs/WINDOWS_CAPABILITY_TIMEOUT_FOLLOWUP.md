# Windows capability-suite timeout follow-up

Record: [DEV-CI-003](DEVELOPMENT_ISSUES.md#dev-ci-003--windows-capability-suite-implicit-daemon-delays).
Updated: 2026-11-28 (America/Denver). Owner: CI/Test infrastructure maintainers.
Local correction verified; PR review, current-head CI and merged-main verification
remain required for disposition.

## Cause and focused correction

On clean main `9c1586fa27d8a93dd22dd95a1247cbb1aa592bfc`, collection imports
`aetherra_os_launcher`, whose development default sets an absent registry URL to
`http://127.0.0.1:3030`. Test setup had not explicitly left this optional daemon
unconfigured. Hub startup and metrics export fall back through
`get_kernel_status` to `http_get_status`, including its real Guardian preflight.
In the measured Windows environment, connecting to the unstarted daemon waited
for the existing two-second client timeout, repeatedly.

The bounded baseline retained **47 daemon connection timeouts totaling 94.36
seconds** before its 290-second supervisor stopped it. Stacks at 60 and 260
seconds show the real registry-client HTTP path. The last active node was snapshot
replay; the preceding waits were distributed across tests. This establishes an
accumulating cost, not that the last test was stuck. The baseline also recorded
70 successful daemon connections later in the selection. Summed socket
times can overlap across threads and are not a wall-clock partition.

A single-variable control on unchanged source explicitly set the registry URL to
empty before collection. It completed with no registry connections. The source fix
in `8cf7d424572107477056c134eea71bae331a11dd` adds the same default to
`tests/conftest.py` before collection, using `setdefault` to preserve explicit URLs.
It does not replace HTTP, change production launch behavior or shorten timeouts.
An autouse fixture would run too late to prevent this import-time default.

## Verification

The [source-bound receipt](evidence/windows_capability_registry_2026-11-28.json)
contains exact commands, environment, active nodes, stack frames, counts, exits and
raw-log hashes. Runs were sequential in one fresh clone with the same Windows
Python 3.13.7 environment, isolated temporary paths and offline model settings.
Only task-owned processes were eligible for cleanup.

| Run | Process wall time | Outcome | Registry socket calls |
| --- | ---: | --- | ---: |
| Unmodified baseline | 290.19 s | Exit 124 at unchanged 290-second budget; no summary | 117 |
| Same source, explicit-empty URL control | 188.0 s | Exit 0; 170 passed / 5 skipped | 0 |
| Source fix, no external URL override | 185.72 s | Exit 0; 170 passed / 5 skipped | 0 |
| Committed fix, socket instrumentation removed | 186.21 s | Exit 0; 170 passed / 5 skipped | Not instrumented |

No owned processes survived any run's cleanup. The final repeat also removed the
disposable `PYTHONPATH` override; it retained only the existing phase diagnostics.
The four new subprocess regressions execute the real test bootstrap followed by
launcher import: unset and explicit-empty URL, plus explicit real HTTP with an
allowed and a Guardian-denied caller. Before correction, the unset case failed
with `collection enabled an unowned daemon`; the other three passed. The final
registry/Hub/signing selection passed **130 tests and 5 subtests**. Existing real
daemon ownership tests still exercise startup and cleanup, including assertion failure.

The five Windows skips remain: missing reflection emotion-detector module,
Windows SIGTERM semantics, two disabled-STORM cases, and the STORM empty-recall
persistence limitation tracked separately in DEV-STORM-001. No skip was added.

## Operator checks

From an isolated checkout and the installed test environment, with no explicit
registry URL and dotenv disabled, run:

```powershell
python -m pytest -q -rs -o addopts= tests/capabilities
python -m pytest -q -o addopts= tests/unit/test_registry_environment_isolation.py tests/unit/test_registry_daemon_ownership.py
```

Integration invocations that intentionally supply `AETHERRA_REGISTRY_URL` retain
that endpoint and its Guardian checks. The first command is ordinary pytest;
the archived Windows verification supervisor additionally imposed a 290-second
process bound. CI retains its existing diagnostic supervisor and five-minute step
limit. No workflow or policy file changes are needed by this fix. Current-head
CI results and links are recorded in the follow-up PR.

## Limits and disposition

Windows IPv6 `localhost` attempts still incur measurable connection delays; this
change neither diagnoses their underlying host cause nor changes address selection.
The two passing full runs support this narrow collection-isolation correction;
they do not guarantee every environment's duration. Retain the failed baseline.
No common cause is established with historical Linux DEV-CI-001, prior watchdog
errors or checkpoint delays, and those records are not closed here.

Guardian, Security, approval boundaries, production registry defaults, the
five-minute CI limit and signing enforcement are unchanged. PR CI runs signing
regressions; production secret-backed signing remains main-only and cannot be
claimed from a PR pass. No new install, browser, live-model, physical-keyboard or
broader alpha GO is claimed. CI/Test infrastructure maintainers must review the
causal correction, current-head CI and merged-main evidence before final disposition.
