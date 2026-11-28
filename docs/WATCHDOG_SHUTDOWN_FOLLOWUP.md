# Watchdog shutdown follow-up

Record: [DEV-HOMEOSTASIS-001](DEVELOPMENT_ISSUES.md#dev-homeostasis-001--watchdog-shutdown-lifecycle),
[GitHub #373](https://github.com/AetherraLabs/Aetherra/issues/373). Updated 2026-11-28.
Disposition: cause established and correction verified locally; maintainer review,
current-head CI and merged-main verification remain required before closure.

## Cause and correction

Baseline `5e62414eaadd5932c386b77099abfc8105ae203d` reproduced the fatal watchdog
error in all three Windows normal-launch profiles (Self-Incorporation unset,
explicitly enabled and explicitly disabled). A callback on the watchdog's own loop
captured `HomeostasisWatchdog._watchdog_loop` awaiting `asyncio.sleep` at shutdown.
`stop()` called `loop.stop()` while `run_until_complete()` still owned that pending
task. Closing the loop left the task unfinished. Every process exited 0; those exits
did not establish cooperative settlement.

Implementation `01facab3cdf04c56d0483a633beab3c52ecff9f0` closes monitoring intent,
requests task cancellation on its owning loop, and lets async cleanup complete.
The watchdog drains remaining tasks, async generators and its default executor
before closing the loop. Cancellation during startup or retry sleep is expected
shutdown, not a fatal thread error. A dependency that consumes cancellation cannot
start another monitoring interval after stop intent.

The existing five-second thread-join budget is retained. `stop()` returns `True`
only after the thread has exited; `False` means settlement is pending or timed out.
A timeout keeps the watchdog reference and logs incomplete shutdown. Restart cannot
replace the still-live watchdog. Repeated stop does not interrupt cancellation
cleanup. Self-stop requests cancellation without joining its own thread. Existing
callers can continue ignoring the result; Homeostasis uses it to retain ownership.

This is cooperative settlement, not forced termination of arbitrary blocking code.
A noncooperative dependency may keep the non-daemon thread/process alive after the
join budget. The controlled timeout tests release that dependency during cleanup;
they prove truthful timeout reporting and retained ownership, not universal exit.
No autonomous recovery authority or cross-loop orchestrator restart is added.

## Evidence

The [compact receipt](evidence/watchdog_shutdown_2026-11-28.json) retains source
identifiers, task frames, outcomes and raw-log hashes. Frames contain code locations,
not locals, secrets or private conversations.

- Before production edits: eight new lifecycle tests failed. They exposed unfinished
  awaits, skipped async cleanup, self-join and loss of unsettled ownership.
- Eleven watchdog regressions cover monitoring/retry waits, in-flight cancellation,
  startup/stop races, child cleanup, self-stop, consumed cancellation, retained
  timeout ownership, blocked restart and executor settlement.
- The broader Windows lifecycle, Homeostasis and Guardian selection: **270 passed**.
  The final watchdog/controller regression run: **20 passed**.
- Checkpoint/session/retention and Homeostasis integration Guardian checks:
  **315 passed**. Release signing/policy checks: **58 passed, 5 subtests passed**.
- Three normal full-launch profiles against the committed implementation exited 0,
  with no watchdog errors, no remaining watchdog-loop tasks, a closed loop and a
  terminated watchdog thread. The 60-second probe shutdown limit is unchanged.
- The first instrumented post-fix probe incorrectly omitted the new stop result,
  producing an incomplete-shutdown diagnostic despite settled work. Its failed
  receipt is retained. Correcting the wrapper's return value produced the later
  passes; no production workaround was made for that instrumentation error.

The broad Windows capability diagnostic reached its unchanged 290-second budget
with `test_static_security_scan_baseline` active, after 82% progress. Its process
supervisor left no survivors. That security test passed independently (exit 0).
The timeout and active-phase/stack artifact hashes remain in the receipt. This is
not a full capability pass, nor an established watchdog cause or host-contention
explanation. Current PR results record subsequent serial and Linux CI outcomes;
they do not erase this failure or close #381's historical timing attribution.

The supported launch path remains `aetherra_os_launcher.py --mode full --no-gui
--config PROFILE/launcher.json`, using the existing synthetic isolated-profile
harness and deterministic context responder. These are automated SIGINT checks,
not physical keyboard, browser, live-model, fresh-install or extended-soak evidence.
No full default Windows-suite pass or broader alpha GO is claimed. Historical
checkpoint delays, #42's startup/opt-in question and #381's historical CI timing
attribution remain separate open records.

## Repeat the checks

From the reviewed checkout, activate the existing supported development environment
(the recorded Windows run used Python 3.13.7). The embedding model must already be
cached for offline normal-launch checks. The probe prepares fresh synthetic profiles
and uses an offline generation double; it does not use a private conversation.

```powershell
python -m pytest -q -o addopts= tests/unit/test_homeostasis_watchdog_shutdown.py tests/unit/test_homeostasis_shutdown_cancellation.py
$probeOutput = Join-Path $env:TEMP ("aetherra-watchdog-" + [guid]::NewGuid().ToString("N"))
python tools/inspect_watchdog_shutdown.py --output $probeOutput
python tools/python_quality.py
```

Inspect `receipts.json` and each profile's `watchdog-shutdown.jsonl`. Success requires
all captured tasks done, zero remaining tasks, `thread_alive=false`,
`loop_closed=true`, zero watchdog errors, no forced process termination and exit 0.
The runtime interval remains 30 seconds; tests shorten only controlled test budgets.
CI adds these regressions to the existing cancellation step. The capability step's
five-minute timeout, Guardian/Security policy, approval gates, signing key and signed
production-release requirements are unchanged. PR checks exercise signing tests;
production signing runs only on main pushes and is not a PR signing pass.
