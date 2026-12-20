# Contributing

Welcome to Aetherra. You can improve a confusing instruction, report a
bug, add a regression test or propose a change. Aetherra is the persistent
system. Lyrixa is her conversational persona.

Read the [code of conduct](CODE_OF_CONDUCT.md) and [privacy guidance](PRIVACY.md)
before posting. For setup questions, see [Support](SUPPORT.md).

Quick links:

- [Docs consistency check](tools/verify_docs_consistency.py): run `python tools/verify_docs_consistency.py`.
- [Development issue register and evidence practice](docs/DEVELOPMENT_ISSUES.md)

## Your first pull request

**Start from `dev` and open your pull request against `AetherraLabs/Aetherra:dev`.**
Documentation, tests, bug reports and code changes are welcome. You can
[report a bug or propose work](https://github.com/AetherraLabs/Aetherra/issues/new/choose)
without installing Aetherra. For vulnerabilities, use [private reporting](SECURITY.md).

For a small documentation edit, switch to `dev`, open the file on GitHub,
choose the pencil icon and follow the prompts to fork and propose a change.
Check the base repository and branch before submitting.

For local work, [fork Aetherra](https://github.com/AetherraLabs/Aetherra/fork).
Copying only the default branch is enough. Replace `YOUR-USERNAME` below
with your GitHub username and choose a short branch name for your change.

```bash
git clone https://github.com/YOUR-USERNAME/Aetherra.git
cd Aetherra
git remote add upstream https://github.com/AetherraLabs/Aetherra.git
git fetch upstream dev
git switch --no-track -c clarify-install upstream/dev
```

Make your change. Run the checks relevant to the files you changed and
explain what you verified. For example, preview a Markdown edit and open
its links. For runtime changes, follow the [installation guide](docs/DESKTOP_INSTALLATION.md)
and run the affected tests. Use synthetic examples and keep credentials,
personal data and local configuration out of commits.

```bash
git add -- CONTRIBUTING.md
git diff --cached --check
git diff --cached
git commit -m "docs: clarify installation instructions"
git push -u origin clarify-install
```

Replace the example file and commit message with your own. Open
[Compare changes](https://github.com/AetherraLabs/Aetherra/compare),
choose **compare across forks**, then select your fork and topic branch
as the head. Leave the base on **AetherraLabs/Aetherra → dev**. Link the
issue if applicable, summarize the change and include test results or
limitations. First-time contributors may need a maintainer to approve
the workflow run. Push follow-up commits to the same branch.

## Maintainer promotion

Use `dev` for all changes, including fixes and dependencies. Review changes
and checks there first. Only promote the repository's own `dev` to `main`
through a [release pull request](https://github.com/AetherraLabs/Aetherra/compare/main...dev).
Use a merge commit after checks pass. Production signing runs on `main`.
After publication, fast-forward `dev` to the generated release commit when
possible, or merge `main` back into `dev` if development has advanced.
Keep both permanent branches. Retire temporary branches after merge.

GitHub requires the promotion source check, quality gates and resolved
review conversations. The dedicated release App publishes generated
version metadata after signed CI. It has no exception to the deletion
or force-push protections. See [Security](SECURITY.md#release-verification)
for artifact verification and [Governance](GOVERNANCE.md) for human review
requirements.

## Finding work

Start with [the contributor backlog](https://github.com/AetherraLabs/Aetherra/issues/375)
or [good first issues](https://github.com/AetherraLabs/Aetherra/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22).
Discuss scope and verification before implementing. Status and priority labels
guide planning; they do not grant runtime authority or imply release acceptance.
Use synthetic data and follow [SECURITY.md](SECURITY.md) for private vulnerability
reporting.

## Governance & Compliance Expectations

Submit only work you have the right to contribute under
[GPL-3.0-or-later](LICENSE). Keep attribution and SPDX notices intact.
Identify third-party sources and their licenses in your PR. See
[distribution guidance](LEGAL_COMPLIANCE.md) and [dependency review](LICENSE_POLICY.md).
No release credentials are needed to contribute.

When submitting PRs that affect dependencies, licensing, or release engineering:

- Follow the [license review steps](LICENSE_POLICY.md#review-a-dependency-change) for the lock under test. Investigate any UNKNOWN entries.
- If adding a new override in `license_overrides.yml`, include justification in the PR description.
- Do not add strong copyleft runtime dependencies without an ADR reference.
- Ensure `pytest -q -o addopts= tests/tools` passes (governance tooling tests).
- For build/release changes, run `python tools/packaging_smoke.py` locally.

## Adding Tests

- Place license governance tests under `tests/tools`.
- Use failure injection patterns in `tests/failure_injection` for resilience scenarios.

## Development Issues and Evidence

Track unresolved defects, recurring failures and readiness limitations in the
[Development Issue Register](docs/DEVELOPMENT_ISSUES.md), and link affected PRs to
the stable record. Preserve source-bound failures and separate verified findings
from hypotheses. Passing reruns or improved diagnostics do not close an unknown
cause; use the record's closure criteria or an explicitly reviewed disposition.
Keep future runtime incident records separate from development issues.

## Version Badge Drift

Run `python tools/verify_version_badge.py` to check the README against the project version, as CI does.

## .aether Script Signing & Pre-commit Hook

All `.aether` workflows and scripts must include an up-to-date `# @signature:` header.

Git clones do not install local hooks. For an intentional script change,
review the diff and use the repository tooling with the path you edited.
The signer writes to the file. Never use or request the release key.

```bash
python tools/sign_aether.py path/to/changed.aether
```

Verify all signatures & static risk locally (strict mode):

```bash
python tools/verify_aether_scripts.py --root . --strict --fail-on-any-risk
```

Dry-run the pre-commit signer (show which files would be re-signed without modifying them):

```bash
python tools/precommit_sign_aether.py --dry-run path/to/changed.aether
```

CI runs the strict `aether-verification.yml` workflow. Investigate any failure before merging.

## Deprecations & Lifecycle

Active deprecations are tracked to ensure safe removal after a stability window.

**Recently Completed:**

- Legacy Hub script (`aetherra_hub_server.py`) — fully migrated to `aetherra_hub.compat` module (removed).

If proposing a new deprecation, open an issue with label `deprecation-proposal` containing:

1. Rationale and replacement path
2. Planned enforcement layers (tests, hooks, gates)
3. Migration impact assessment
4. Target earliest removal version

Approved proposals should add a tracker doc under `docs/DEPRECATION_TRACKER_*.md` and an entry in `CHANGELOG.md` under Deprecations.

<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- SPDX-FileCopyrightText: 2025 Aetherra Labs and Contributors -->
