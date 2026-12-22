# Aetherra engineering instructions

Read README.md, engineering.json, ENGINEERING.md and any scoped guidance. Start focused work from dev. Inspect the actual launcher, consumers and test fixtures before changing behavior. Preserve existing user work.

- Trace requests through the Hub, runtime, policy checks and persistence. Add a regression test for the behavior and its failure path. Update the relevant docs/AETHERRA_*_SYSTEM.md when behavior or completion status changes.
- Preserve explicit Guardian and capability decisions. Keep proposal, review, approval, execution and outcome learning separate. Never use permissive policy or fallback responses as acceptance evidence.
- Treat memory, observer checkpoints, credentials and local logs as private. Use synthetic facts in disposable profiles. Never commit runtime databases, models, logs, audit payloads or build outputs.
- Keep plugin activation, signing, external calls and self-modification within the existing permission boundaries. Do not install plugins, enable paid providers, publish or operate on a personal profile by default.
- Use the applicable platform lock. Report the revision, environment, test counts, skips, fallback status and any processes still running. Distinguish a deterministic responder from live model behavior.
