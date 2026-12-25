<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
<!-- SPDX-FileCopyrightText: 2025 Aetherra Labs and Contributors -->

# Aetherra Stewardship Statement

This document clarifies that **Aetherra Labs** is the official steward of the Aetherra project, its language artifacts, and release process.

## Scope of Stewardship

| Area                          | Steward Responsibilities                      | Community Role             |
| ----------------------------- | --------------------------------------------- | -------------------------- |
| Roadmap & Vision              | Long-term direction, phase criteria           | Feedback / RFCs            |
| Releases                      | Versioning, signing, CHANGELOG integrity      | Validation & testing       |
| Security & Compliance         | Vulnerability intake, embargo handling        | Responsible disclosure     |
| Licensing & Policy            | SPDX integrity, license compatibility reviews | Raise incompatibilities    |
| Workflow Language (`.aether`) | Grammar evolution, signing format             | Proposal & experimentation |
| Metrics Stability             | Backward compatibility windows                | Early adoption feedback    |

## Attribution Standard

All new source files must include:

```text
SPDX-License-Identifier: GPL-3.0-or-later
SPDX-FileCopyrightText: 2025 Aetherra Labs and Contributors
```

## Release Signing

Releases are considered official only if:

1. Tag is cryptographically signed with an Aetherra Labs steward key.
2. CHANGELOG entry matches repository state (hash check by tooling upcoming).
3. Quality gates (capabilities + metrics assertions) pass at tag time.

## Release evidence

The [release workflow](.github/workflows/release.yml) verifies successful
production signing on the exact `main` revision. The AetherraLabs Release
App authenticates publication. A separate Ed25519 signature binds the
manifest to the hashes of the listed distributions.

For [beta.36](https://github.com/AetherraLabs/Aetherra/releases/tag/v0.5.0-beta.36),
the [publication run](https://github.com/AetherraLabs/Aetherra/actions/runs/50553689776)
succeeded and both downloaded distribution hashes and the manifest
signature verified. The annotated Git tag contains no GPG or SSH
signature. It therefore lacks the separate tag signature required above.

Check a fetched tag with `git verify-tag v0.5.0-beta.36`. Distinguish a
missing signature from an unavailable verification key. Retain the
result with the release evidence. Neither a bot identity nor a signed
manifest satisfies the tag-signature requirement.

## Escalation Channels

| Topic                      | Contact                                                   |
| -------------------------- | --------------------------------------------------------- |
| Governance                 | [governance@aetherra.dev](mailto:governance@aetherra.dev) |
| Security / Vulnerabilities | [security@aetherra.dev](mailto:security@aetherra.dev)     |
| Licensing                  | [legal@aetherra.dev](mailto:legal@aetherra.dev)           |
| General Steward Queries    | [steward@aetherra.dev](mailto:steward@aetherra.dev)       |

## Trademark & Branding

"Aetherra" and related marks are stewarded by Aetherra Labs. Use is permitted in descriptive, nominative contexts. Do not misrepresent forks as official distributions.

## Change Control

Stewardship modifications require: PR + 72h public comment + steward approval.

---
For public clarification, [open a discussion](https://github.com/AetherraLabs/Aetherra/discussions). For vulnerabilities, use [private reporting](https://github.com/AetherraLabs/Aetherra/security/advisories/new).
