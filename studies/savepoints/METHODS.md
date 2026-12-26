# Reproduce the live-reference experiment

Run these commands from the repository root. Use a full clone of the [experiment branch](https://github.com/AmoghReddy45/veyl-foundry-lite/tree/foundry-savepoint-trial) with LF line endings. This panel reuses public source snapshots from prior studies with **new task text, submissions and checks**. Earlier tasks are not reused. No inference is needed to verify the observations.

## Verify the evidence without running submissions

Use Python 3.11–3.13. Only the two `foundry_lite` commands and the optional `--cli` cross-check need the package dependencies.

```sh
python3 -m pip install .
python3 -m unittest discover -s studies/savepoints -p test_history.py -v
python3 studies/savepoints/ledger.py
python3 studies/savepoints/history_report.py
python3 studies/savepoints/recount.py --cli
python3 studies/savepoints/identity_panel.py
python3 studies/savepoints/roundtrip.py
python3 studies/savepoints/mutation.py
python3 studies/savepoints/transfer.py
python3 studies/savepoints/fixed_budget.py
python3 studies/savepoints/history_tables.py --check
python3 studies/savepoints/explorer.py --check
foundry-lite compare studies/savepoints/records/paired.csv --baseline fresh --candidate retained
foundry-lite compare studies/savepoints/records/unreviewed.csv --baseline fresh --candidate retained --json
```

For a source archive, skip only the Git history check. [ledger.py](ledger.py) checks the exact chain, paths, bytes and chronology relative to the recorded generation timestamps. It cannot provide independent proof of what anyone saw. [history_report.py](history_report.py) verifies the record manifest, design and attempt hashes, recomputes eligibility, all eleven methods, three analyses and the paired exports. [recount.py](recount.py) independently reads serialized observations and literal anchors, reconstructs all decisions, enumerates the exact sign distribution and optionally compares them with the [portable CLI](../../docs/paired.md).

## Execute the saved diffs

This path runs third-party and generated Python. Inspect it first and use a disposable machine without credentials or sensitive data. The recorded system used CPython 3.12.16 on Apple silicon and macOS 26.7.4. The [worker](../repositories/worker.py) depends on macOS Seatbelt and Python 3.12. Use Git and network access during setup.

```sh
set -eu
cd studies/savepoints
work=$(mktemp -d)
python3.12 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install -r requirements.txt
"$py" parents.py "$work"
"$py" bench.py "$work"
"$py" evaluate_history.py "$work" replay
"$py" identity_panel.py --work "$work"
"$py" roundtrip.py --work "$work"
"$py" mutation.py --work "$work"
```

- [parents.py](parents.py) uses the previous [snapshot helper](../prospective/lab.py) with this trial's [ten pins](pins.json) and its own module selection. For TOML Kit it restores the pinned fixture submodule. All source digests and exact baseline test outcomes must match, including the two skips. Module coverage is bounded. The unmodified packages pass these tests before implementing the feature.
- [bench.py](bench.py) checks the unmodified parent against the visible example and then runs both expected-value calculations and the two deliberate faults. The package-specific [fixture](fixtures.py) contains a checkpoint callback for the reference. Its source is removed before executing submissions. An operational history stores inverse actions and a cursor. The separate symbolic method stores edit positions and directly reapplies surviving operations on a clean parent. Both use the same client logic and were written by the same author.
- [evaluate_history.py](evaluate_history.py) checks the attempt inventory, reapplies ordered line edits against pristine sources, compares each unified diff, compiles edits and independently reruns the visible example. It recomputes the two probe streams and checks the previously committed selection before replaying every reserved result and upstream roster. It stores only test failures and a digest of the full test event map. Overlay those failures on [parents.json](parents.json) to reconstruct each event map.
- [identity_panel.py](identity_panel.py) independently verifies the later [secondary diagnostic](SUPPLEMENT.md). Its outcomes are outside all three decision analyses.

- [roundtrip.py](roundtrip.py) executes each additional [client](clients.py) twice on its parent with no history. Both runs must agree and the edit must change the projection. Each original patch must match that parent without history. With history, compare the initial, committed, undone, aborted and redone states against the parent sequence A, B, A, A, B. Both traversals must succeed and cancellation must propagate the exact exception. See [plain results](client-parents.json) and [all agent outcomes](client-observations.json).
- [mutation.py](mutation.py) generates 180 separate variants from the submissions. Each [record](calibration.json) identifies an original patch key, a transformation and the zero-based replacement and line positions within each changed file. It records the digest of the modified unified diff, visible outcome, and for each other stage the digest of the complete ordered outputs, mismatch indices and first witness. Live replay requires an exact match. The portable check verifies the transformations, witness structure and matrix without executing patches. [Transfer](transfer.py) and [fixed budget](fixed_budget.py) independently count optimal subsets. See the [explanation](TRANSFER.md).

The evaluator launches separate worker processes for the visible execution, each observer, reserved cases and upstream tests. Within one stage, scenarios use new client objects but share a Python interpreter. The worker restricts reads and writes, denies network access, checks import locations and enforces time, CPU and file limits. There is no hard memory cap. Code and tests can share process state. This is a reproducibility harness and does not establish resistance to malicious submissions.

## Trace notation

| Symbol | Operation |
|---|---|
| `a` | Change the observed component in place |
| `b` | Replace it, possibly by deleting and reintroducing it |
| `c` | Change related package state |
| `(…)` | Commit an edit |
| `[…]` | Raise a specific exception and require rollback with that exception |
| `-` / `+` | Undo / redo |
| `!` | Attempt undo and redo within an edit. Both should raise RuntimeError. These scripts also check rejection of zero capacity on a separate target. |

The symbols have concrete implementations in [fixtures.py](fixtures.py). The primary script `(ab)-` edits the existing component, replaces it and undoes the commit. A fresh lookup and the original handle are each read once, on separate runs with a common expected answer. No held-back script equals a probe. Shared operations and subexpressions are intentional.

For each [reserved script](episodes.py), the harness maintains its own stack of the client handles belonging to committed versions. Its choice of handle follows requested history semantics, regardless of what the submission returns. A further successful edit appends through that reference. The ordinary package API observes whether the edit is live. The audit also checks traversal booleans, exception handling, constructor limits on boundary scripts and target identity inside edit scopes. It does not inspect every intermediate state. In particular a mismatch in a short probe and a pass on the reserved panel can coexist.

## Follow an observation

1. Start at [attempts.csv](records/attempts.csv), then find the session's diff and replacements in [attempts](records/attempts). Each patch key is the SHA-256 digest of compact, key-sorted UTF-8 JSON containing the package name and exact diff.
2. Look up that key in [selection.json](records/selection.json) for six fresh and six retained observations. The candidate program never receives the reference implementation. A selector sees only outputs, bucketed by serialized value or one common error category. The choices list every maximizing question using zero-based indices. Ties are integrated uniformly.
3. [Audit files](records/audit) contain the 252 ordered outcomes. In [episodes.py](episodes.py), iterate families in declaration order, then scripts, then limits 1, 2 and 3, then method and package constructors. The [controls](controls.json) are indexed identically. [Results](records/results.json) use zero-based positions. The [offline viewer](index.html) uses one-based case numbers for display.
4. [paired.csv](records/paired.csv) lists every eligible session with automated labels. The [review template](records/unreviewed.csv) leaves human decisions pending. Random and adaptive choices appear as exact fractions. Trial summaries round decimal results to nine places.

## Collection and human review

The [design](design.json) includes prompt hashes, locked inputs, CLI flags, order and limits. [run_trial.py](run_trial.py) uses the previous [CLI runner](../repositories/agent.py), copied virtual environments and full working trees without history. The generation sandbox is workspace-write with memory reads, web, apps and delegation disabled. It cannot guarantee that a model has never encountered this code. Service-side routing is unpinned. Cached input is part of total input and elapsed seconds overlap.

To inspect one exact prompt from this directory, use `python3 -c 'from run_trial import TASKS, agent; print(agent.prompt(TASKS["networkx"]))'`. The separate `--collect` mode launches 30 hosted sessions and consumes account usage. It is unnecessary for reproduction. The recorded tasks are public and retired. A future blind panel needs fresh requests and its own commitments.

```sh
python3 queue_review.py "$work/unreviewed"
```

This generates new random packet IDs for distinct qualified patches. Give any future reviewer only the `review` directory, keep `coordinator` private and collect individual witnesses and uncertainty. Public release permits lookup, so prior exposure should be recorded. No human labels or contacts are included here.

Diff context belongs to the pinned projects. [Click and Rich notices](../repositories/licenses) and [the other eight project notices](../prospective/licenses) are retained from the previous public studies. No upstream maintainer endorsement is implied.
