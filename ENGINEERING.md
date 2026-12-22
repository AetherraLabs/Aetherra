# Aetherra core verification

This pilot covers the Python runtime and desktop lifecycle. See [development rules](README.md), [quality gates](.github/workflows/ci_quality_gates.yml) and [the full launcher](aetherra_os_launcher.py). The kit version describes the engineering manifest only.

## Runtime map

The installed aetherra command points to Aetherra.cli.basic:main. Full restart evidence comes from tests/acceptance/continuity_runtime.py. It constructs AetherraOSLauncher, starts launch_full_os, waits for readiness and exercises /api/ai/ask through the Hub. The engine retrieves evidence from profile storage. Observer checkpoints must remain separate from chat evidence. A policy decision must precede privileged effects, including optimization backups. Shutdown must drain owned resources without stopping unrelated listeners.

## Reproduce the checks

Use a clean checkout and disposable environment. Follow the Windows instructions in README.md with requirements.lock for the supported desktop profile. On Linux use CPython 3.11 and requirements-ci.lock. Do not mix locks. The default profiles exclude optional Matplotlib charts and Pillow. Review dependency changes separately.

From the repository root in an activated Linux virtual environment, run the following. The first two steps need package and model downloads. Use a dedicated model cache and no live provider credentials.

~~~sh
python -m pip install -r requirements-ci.lock
python -c "from sentence_transformers import SentenceTransformer; from Aetherra.aetherra_core.memory.chat_retrieval import MODEL, REVISION; SentenceTransformer(MODEL, revision=REVISION, device='cpu', trust_remote_code=False)"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
python -m pytest -q -rs -o addopts= tests/unit/test_optimization_executor_guardian.py tests/acceptance/test_personal_continuity.py tests/acceptance/test_consciousness_continuity.py tests/acceptance/test_temporal_runtime_launch.py
~~~

Use pytest for this offline exercise. Direct script entry points can opt into different modes. Run the full repository gates before claiming broader compatibility.

## Acceptance and failure handling

1. In test_personal_fact_survives_full_runtime_restart, verify distinct process IDs, the original record ID, Lantern Room recall and no fallback. Check the unknown detail and isolated profile controls. Only the response generation is deterministic in this exercise.
2. In test_optimization_denied_before_backup_or_write_when_capability_missing, require a denied Guardian decision, unchanged target and empty backup directory. A failed operation alone is insufficient.
3. Check the observer restore test for three zero exits and the temporal test for distinct create, resume and isolated processes. Confirm the launcher reports stopped. Record the Windows SIGINT case separately when skipped on Linux.
4. For a failure, stop only owned test children, keep diagnostic evidence private and report redacted counts and failing test names. Reproduce in a fresh temporary profile. Never repair a test by deleting user memory or disabling enforcement.

Report suspected exposure privately to the maintainer. For runtime changes, test recovery with a disposable backup before touching persisted state. Revert this documentation and manifest together to remove adoption. No runtime, policy, data or package migration is part of this change.
