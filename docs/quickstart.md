# Run and regrade a billing repair

Use Python 3.11 or newer on macOS or Linux. From the repository root, create a virtual environment and install the package.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
task=examples/pipeline-replay-public
foundry-lite run --task "$task" --expect-fail
foundry-lite regrade --run out/latest
foundry-lite run --task "$task" --use-public-solution
foundry-lite replay --run out/latest
foundry-lite regrade --run out/latest
foundry-lite export --task "$task" --output out/task.json
```

The starter returns 290¢ for the Orion invoice instead of 136¢. Its expected rejection makes the first command succeed. The included implementation passes all 60 checks. Each run gets a unique path. `--output` requires a fresh directory. The symlink `latest` points at the last completed run in its parent directory.

To test your own work, repair the starter in [the workspace](../examples/pipeline-replay-public/workspace/pipeline_replay.py), following the [contract](../examples/pipeline-replay-public/CONTRACT.md). Run without either demonstration flag.

- **Exit 0** means a completed pass or the specifically requested starter rejection.
- **Exit 1** means a completed mismatch with the requested outcome.
- **Exit 2** means an execution, configuration or evidence error. Check the log. No assertion score is assigned to an incomplete run.

`replay` prints the stored log. `regrade` checks the file manifest, reruns the saved grader against the saved submission in a temporary copy and compares every decision. It never repeats the optional repair command. `export` writes task metadata. Keep the run directory for regrading.

Read the [execution boundary](security_model.md) before running a command or a bundle. The [paired grader audit](../studies/billing/README.md) works directly from a checkout.
