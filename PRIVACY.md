# Privacy in Aetherra

## Before you share a report

GitHub issues, discussions, pull requests and many CI logs are public.
Use a disposable profile and synthetic examples. Remove personal names,
prompts, file paths, tokens and identifiers from excerpts. Do not attach
a profile, database, environment file or full diagnostic archive.

For a private concern, email <security@aetherra.dev> with the subject
**Privacy report** and the location of the material. Avoid repeating the
sensitive information. If a credential was exposed, revoke or rotate it
and [report the exposure privately](https://github.com/AetherraLabs/Aetherra/security/advisories/new).

## When you run the software

Aetherra can retain facts you tell Lyrixa and retrieve them after restart.
A new chat can still use the same stored memory. Separate local data
directories provide storage separation. Do not rely on chat history
clearing or a profile name for access control.

A profile can also contain operational checkpoints, logs and audit records.
Keep access limited, including access to backups. A path hash can still be
matched against a known path. See [audit privacy](SECURITY.md#file-verification-audit-privacy)
and [personal continuity](docs/PERSONAL_CONTINUITY.md).

Check the configured provider and endpoint before entering sensitive
information. Prompts and retrieved context may be sent to a model service.
Local storage alone does not guarantee offline operation. Model downloads,
plugins, network integrations and remote logging can have separate data
flows. Review their settings and retention policies before enabling them.

Use the [operator runbook](docs/ALPHA_OPERATOR_RUNBOOK.md) to isolate test
data. Confirm which directories and backups belong to a profile before
removing anything. Uninstalling a virtual environment does not erase
separately stored records.

<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- SPDX-FileCopyrightText: 2025 Aetherra Labs and Contributors -->
