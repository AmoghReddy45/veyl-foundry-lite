# Pipeline replay

Follow the [billing contract](CONTRACT.md) to repair [the starter](workspace/pipeline_replay.py). Run commands from the repository root as described in the [quickstart](../../docs/quickstart.md).

The original checker is a frozen baseline. The [revised checker](public_tests/pipeline_replay_public_check.py) checks typed records and deterministic replay independently. The [grader audit](../../studies/billing/README.md) includes the edits and their expected numerical effects.
