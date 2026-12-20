# Installing Aetherra from source

Use a fresh checkout and a separate environment. The supervised Windows
profile uses Windows x64, PowerShell 7.5 or newer, Python 3.13, Git and
Node.js 22.18.0. For documentation edits, [no installation is required](CONTRIBUTING.md).

## Choose the revision

For development, clone the default branch and record its revision.

```powershell
git clone --branch dev https://github.com/AetherraLabs/Aetherra.git Aetherra-dev
Set-Location Aetherra-dev
git rev-parse HEAD
```

For a release, use a separate checkout. This example selects a specific
beta. Replace the tag with the one you intend to test from
[GitHub Releases](https://github.com/AetherraLabs/Aetherra/releases).

```powershell
git clone --branch v0.5.0-beta.36 https://github.com/AetherraLabs/Aetherra.git Aetherra-beta36
Set-Location Aetherra-beta36
git rev-parse HEAD
```

See [release verification](SECURITY.md#release-verification) for the
downloadable wheel and source archive. The source checkout also includes
the operator tools and Observatory build files.

## Install and launch

From the checkout you chose, run the [desktop installation steps](docs/DESKTOP_INSTALLATION.md)
starting at virtual environment creation. Keep your chosen revision unless
you intend to reproduce a historical result. Check the lock, provision the
pinned retrieval model and build the Observatory. Then follow the
[operator runbook](docs/ALPHA_OPERATOR_RUNBOOK.md) for configuration,
launch, readiness and shutdown.

Keep profiles separate from source and virtual environments. Before
removing a checkout, identify any persistent data you intend to keep.
See [Privacy](PRIVACY.md) and [Support](SUPPORT.md).

<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- SPDX-FileCopyrightText: 2025 Aetherra Labs and Contributors -->
