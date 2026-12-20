# Start with Aetherra

Aetherra is an experimental cognitive operating layer. Lyrixa is the
persona you interact with. The supported trial is a supervised internal
alpha. Use synthetic data in a separate profile.

## Choose a starting point

- **Contribute without installing** — [edit a document or report a bug](CONTRIBUTING.md#your-first-pull-request).
- **Run a published build from source** — choose a [release tag](https://github.com/AetherraLabs/Aetherra/releases)
  and follow [Installation](INSTALL.md).
- **Work on the current code** — clone `dev` and record the commit before
  testing. A development checkout may differ from the last release.

## First supervised run

1. Complete the [desktop prerequisites and model setup](docs/DESKTOP_INSTALLATION.md).
2. Follow the [operator runbook](docs/ALPHA_OPERATOR_RUNBOOK.md) to build
   the Runtime Observatory, prepare a disposable profile and launch the full runtime.
3. Check the reported Hub address and readiness in the Observatory. A
   listening port alone does not establish that Memory or chat is ready.
4. If testing [personal continuity](docs/PERSONAL_CONTINUITY.md), tell
   Lyrixa an invented fact. Stop cleanly and restart with the same data
   directory and an empty chat. Ask for the fact in different words.
   Record which responder answered and whether a fallback ran.

If a check fails, keep signing, Guardian and Security enabled. Record the
first failure and follow [Support](SUPPORT.md). Review the
[readiness decision](docs/ALPHA_READINESS_DECISION.md) for verification limits.

<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- SPDX-FileCopyrightText: 2025 Aetherra Labs and Contributors -->
