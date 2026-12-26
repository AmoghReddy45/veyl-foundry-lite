# Verify the source-migration trial

[Results](README.md) · [Precommitted protocol](PROTOCOL.md) · [Secondary checks](SUPPLEMENT.md) · [All decisions](TABLES.md)

## Portable verification

Use a complete Git checkout with LF line endings, Python 3.11–3.13 and Git. Start at the repository root. These commands never run a submitted program or call a model.

```sh
python3 -m pip install .
cd studies/refactors
python3 -m unittest -v test_refactors.py test_transfer.py
python3 ledger.py
python3 post_history.py
python3 check_keys.py
python3 secondary.py
python3 summarize.py
python3 recount.py
python3 tables.py --check
python3 inspector.py --check
python3 challenge.py verify
python3 transfer.py verify
python3 transfer_report.py
foundry-lite compare transfer/paired.csv --baseline longest --candidate disagreement
foundry-lite compare transfer/pending.csv --baseline longest --candidate disagreement --json
foundry-lite compare records/paired.csv --baseline longest --candidate disagreement
foundry-lite compare records/pending.csv --baseline longest --candidate disagreement --json
```

Only the Git history checks require Git metadata. [The first](ledger.py) checks that the public design, supplement and selection commits changed only the listed files, in that order, and that the release descends from the receipt. [The second](post_history.py) traces the chain from the original result through both later design and selection commitments. Session timestamps come from the recording machine. Revision history cannot establish what a person or model could have seen privately.

Open [index.html](index.html) locally. Pick a session and then a numbered input. Q1–Q6 can inform grader selection. The other 26 inputs only determine reserved results. The report embeds the data, displays code as text and has no external dependencies.

## Live reproduction

This path runs public third-party and model-generated Python. Use a disposable machine with no credentials or private data. The [restricted worker](../repositories/worker.py) requires macOS and CPython 3.12. Setup fetches public Git data and dependencies. No Codex account is required for replay.

```sh
set -eu
cd studies/refactors
work=$(mktemp -d)
python3.12 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install -r requirements.txt
"$py" parents.py "$work"
"$py" bench.py "$work"
"$py" evaluate.py "$work" replay
mkdir "$work/native"
ln -s "$work/snapshots" "$work/native/snapshots"
python3.12 -m venv "$work/native/venv"
other="$work/native/venv/bin/python"
"$other" -m pip install -r requirements-native.txt
"$other" check_keys.py --work "$work/native"
"$other" secondary.py --work "$work/native"
"$py" challenge.py replay "$work"
"$py" transfer.py replay "$work"
```

- [parents.py](parents.py) reuses the [snapshot utility](../prospective/lab.py), fetches ten [pinned commits](pins.json) and two test fixture submodules, then checks the entire source digest and the exact event map from selected upstream modules. The roster has 10,399 passing tests and three skips. The 8,903 tinycss2 cases dominate the count. These modules also pass on implementations that lack the feature.
- [bench.py](bench.py) verifies that unmodified parents fail the visible import. It checks the source and answer through the original package and records a digest of each complete panel. Checking source validity or tokenization does not prove the desired binding was selected.
- [evaluate.py](evaluate.py) independently reconstructs submitted changes from ordered line edits, checks the unified diff and compiles the resulting files. It re-runs the visible example and the probes, checks the selection receipt and replays the reserved audit and upstream regression tests. In each upstream record, replace the previously passing IDs in the failure list with failed outcomes to reconstruct the map. Its digest must match. Other changes in collection or skips stop verification.
- [check_keys.py](check_keys.py) and [secondary.py](secondary.py) use only the pristine packages in a separate environment, plus Tree-sitter for JavaScript. They reproduce the [alternate checks](native.py), including the controls that drop one intended edit at a time. Python and SQL are compiled for inspection. Submitted strings are never run as programs or queries in this diagnostic. Only the separate patch replay executes the agent implementation.

The worker restricts file access, denies network access, checks import origins and limits CPU, wall time and file sizes. It has no hard memory cap. Python code shares an interpreter with the current stage's harness. Each stage starts a new process. No claim of security against hostile submissions is made.

## Trace the records

1. [contracts.py](contracts.py) defines ten requests and visible examples. Each attempt in [the inventory](records/attempts.csv) has a matching [session record](records/attempts) with the CLI outcome, prompt digest, aggregate events, timing, usage and exact implementation patch. The patch identifier hashes the compact JSON array of project key and diff. Trials with no qualified patch remain in the inventory.
2. [corpus.py](corpus.py) marks intended sites before substituting concrete names. A tilde changes the token, a caret preserves it, § expands JavaScript shorthand, ¤ covers a CSS hex escape, « requests an uppercase spelling, ÷ inserts a Markdown label and → appends a new bracketed label. Offsets count Python characters in the original buffer. Each example constructs the answer text directly and checks application of the edits in reverse order.
3. [selection.json](records/selection.json) lists all gates, six raw probe results per qualified patch and maximizing question indices, starting at zero. [rules.py](rules.py) computes disagreement without referencing the expected answers. Exceptions are identified by class. Under ties use the fraction of maximizing probes passed. Uniform sampling approves with probability C(h, k) / C(6, k) when h probes pass and k are selected.
4. [Audit records](records/audit) contain the 26 outputs per distinct eligible change. [mismatches.csv](records/mismatches.csv) uses one-based case numbers. Cases 1–13 rename badge to signalKey. Cases 14–26 repeat the templates with meter and kind_id, changing LF to CRLF where possible. The two versions co-vary, so their contrast cannot isolate newline handling. All-repository means give each eligible project equal weight. No case-level independence is assumed.
5. [summarize.py](summarize.py) checks the manifest, reconstructs approval probabilities and calls [Foundry's comparison code](../../foundry_lite/paired.py). [recount.py](recount.py) instead enumerates pairs, subsets and sign assignments directly from the stored observations. It independently checks the reconstructed decisions, counts and effects. Both use the same source annotations. The [CLI guide](../../docs/paired.md) describes pending-label bounds and uncertainty.

## Follow the exploratory comparisons

[The first diagnostic](CHALLENGE.md) uses [new input templates](collisions.py). The [replay](challenge.py) checks the full probe observations against the receipt and compares the 27 reserved outputs per session and language checks against [archived results](diagnostic). All six probes tied and every submission passed all six. All one-answer comparisons have zero change and no informative signs, as do the text and language sensitivities.

[The final design](TRANSFER_PLAN.md) lists the ten sessions inspected for test design. [The bank](transfer_cases.py) defines the six questions and six other templates for each project. Cases 1–6, 7–12 and 13–18 repeat the latter with different names. [The replay](transfer.py) verifies the digest, disjointness checks, all 240 answer controls and both sets of observations. It checks text on clean parents in a separate worker. JavaScript uses Tree-sitter. For SQL the new check adds an outer column reference to the expected alias and compares SQLite plans compiled with and without that extra column. All SQL examples start with SELECT. The original SQL projection accepted a no-op. The new check distinguishes an unchanged query on all 24 SQL cases. It does not prove the intended scope for arbitrary SQL.

[The offline recount](transfer_report.py) checks the earlier ceiling, recalculates pairwise choices, enumerates all subsets to check the probability formula and enumerates sign assignments. It compares every exact mismatch with text and language results. It rebuilds the tables and the [interactive comparison](transfer.html) in memory and checks them against the release. Open the latter locally and inspect Pygments sessions 2 and 3 on Q2, Q3 and reserved input 01. Compare with sqlparse sessions 2 and 3. Displayed question numbers start at one, stored choice indices at zero. Each hash key in the raw observations matches the patch column of [attempts.csv](records/attempts.csv). The [human-label file](transfer/pending.csv) retains no automated judgments in its audit column.

## Generation and future review

The [design](design.json) binds prompts, code, pins, controls, CLI settings and queue order. The [runner](run_trial.py) uses fresh checkouts without Git history, isolated copies of the generation environment and the [existing CLI harness](../repositories/agent.py). To inspect a prompt locally run `python3 -c 'from run_trial import agent,TASKS; print(agent.prompt(TASKS["parso"]))'`. The separate `--collect` mode consumes signed-in usage. All released requests are retired. A blind replication would require new tasks.

`python3 queue_review.py "$work/private"` generates distinct randomized, unscored packets. Only the review directory should ever go to reviewers. The coordinator mapping is private. Record any prior exposure to the public results. The [pending file](records/pending.csv) has no judgments. No reviewer was contacted.

Diff context is subject to the original project terms. Notices for the new projects are [here](licenses). The other six are [retained with the first panel](../prospective/licenses). Upstream projects have not endorsed this study.
