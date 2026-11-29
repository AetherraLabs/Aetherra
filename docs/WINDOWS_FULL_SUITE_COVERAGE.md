# Windows full-suite coverage isolation

Reviewed: 2026-11-28 (America/Denver). Scope: [DEV-CI-004](DEVELOPMENT_ISSUES.md#dev-ci-004--nested-diagnostic-coverage-file-collision).
Base: main `3d7d80487df9b3f834a8dddbe2e579234e571bf5`, Windows x64 / Python 3.13.7.
This corrects test-output isolation, not runtime behavior or alpha acceptance.

## Two distinct observations

The [P1 Self-Incorporation run](RUNTIME_EVIDENCE_P1_SELFINC.md) ended at its external
900-second local observation budget, after 31 completed calls. Its final personal-continuity
call started 852.80 seconds after collection began. Retained samples at 60, 300, 600 and
850 seconds show different progressing tests; none samples that final call. The test name
at cutoff does not establish a hang. This historical working tree preceded final P1 corrections;
it must not be described as clean main or replaced with the later pass.

On unchanged current main, the isolated personal-continuity case passed in 140.35 seconds.
The full default suite then completed **4,556 passed, 49 skipped and five passing subtests**,
but exited **3** during coverage finalization after 2,391.81 seconds of pytest execution.
The supervisor recorded 2,413.38 seconds, no timeout and no surviving owned processes.
This is a failed suite, not a coverage pass:

```text
coverage.exceptions.DataError: Can't combine branch coverage data with statement data
```

The enclosing suite collected branch data. A nested diagnostic test inherited its
`COVERAGE_FILE` and replaced the main database with statement-only measurements of
`tools/ci_capabilities_phase.py`. Its parent parallel database still contained branch data.
Running only that existing test reproduced exit 3 in 3.49 seconds. This mechanism is established
for the new finalization failure; the earlier cutoff never reached coverage finalization.

## Focused correction and regressions

The existing selected-pytest probe now sets a private `COVERAGE_FILE` under its own `tmp_path`.
The probe still launches real selected and nested pytest processes, verifies plugin scope,
and checks actual measured files and executed lines. Production quality-gate commands and
coverage scope remain unchanged.

Two regression cases seed real parent coverage databases, one with statements and one with
branches. Both failed before the fix because the child changed the parent bytes. After the fix,
they require the parent file to remain byte-identical and the child to write its own file.

| Check before publication | Result |
| --- | --- |
| New parent-preservation regressions, before fix | 2 failed, 4.27 seconds |
| Complete focused diagnostic test module, after fix | 7 passed, 7.52 seconds |
| Related diagnostics, quality controls/reports and release signing with branch collection | 104 passed, 11 Linux-only skips, 23.12 seconds; exit 0 |
| Changed-file Ruff, Ruff format, Black, isort | Passed |

The combined focused run uses `--cov-fail-under=0` and measures no default application modules
(`No data to report`). Its successful exit establishes finalization behavior, not application
coverage or satisfaction of the full default coverage gate. Final full-suite and hosted CI outcomes belong
to the associated follow-up PR. The [structured receipt](evidence/windows_full_suite_coverage_2026-11-28.json)
binds source bytes, commands, failed and passing results, control hashes and retained log hashes.

## Operator reproduction

Use a separate source checkout and a test environment with repository dependencies installed.
Provision the pinned continuity embedding model before going offline. Use an isolated
HOME/USERPROFILE/state and temporary directory, exclude ambient provider secrets, and set
`AETHERRA_SKIP_DOTENV=1`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1` and UTF-8 Python I/O.
The recorded run reused the existing Python environment and model cache; it was not a fresh install.

From the repository root, the focused behavior check is:

```powershell
python -m pytest -q -o addopts= tests/tools/test_quality_gate_diagnostics.py
```

For the full default selection, retain repository addopts, coverage scope, branch collection
and the 22% gate. Use new output/temp destinations for each attempt:

```powershell
$env:AETHERRA_CI_DIAGNOSTICS = (New-Item -ItemType Directory ../full-suite-diagnostics).FullName
$env:COVERAGE_FILE = Join-Path $env:AETHERRA_CI_DIAGNOSTICS 'parent.coverage'
python -m pytest -p tools.ci_capabilities_phase -o faulthandler_timeout=60 `
  --cov-report=term-missing --cov-report=xml:../full-suite-diagnostics/coverage.xml `
  --cov-report=html:../full-suite-diagnostics/htmlcov `
  -o cache_dir=../full-suite-cache --basetemp ../full-suite-temp `
  --junitxml=../full-suite-diagnostics/junit.xml -rs
```

The receipt records the exact verified absolute command and output paths. The external Windows
supervisor used a 3,600-second **local observation** limit, sampled stacks and checked owned
process cleanup. The portable command above does not install that external supervisor.
Faulthandler's 60-second diagnostic is a stack dump, not a test deadline or failure result.
No repository timeout was raised: the CI capability step remains five minutes, its supervisor
290 seconds, and quality gates retain their 900/1,500-second limits. Existing child deadlines,
coverage thresholds, Guardian, Security, approvals and release signing remain enforced.

## Disposition and limits

DEV-CI-004 remains INVESTIGATING pending PR review, full verification and merged-main verification.
The five-minute capability selection and full default Windows collection are different workloads.
Do not treat the local observation limit as a CI configuration change or a runtime performance fix.
DEV-CI-001, DEV-CI-002 and the checkpoint records retain their independent failures and unknown causes.
This evidence does not establish live-model, browser, physical-keyboard, fresh-install or broader GO.
Production release signing is enforced on main push; PR signing regressions do not constitute a
new production release-signing pass. Raw synthetic diagnostics remain outside the repository.
