# Reproduce the prospective workflow trial

Read the [protocol](PROTOCOL.md) for the frozen decision rule and [results](README.md) for its application. All released workflows are retired. Replaying the recorded work requires no inference, subscription or model credentials.

## Verify the numbers without executing submissions

Use a full Git checkout, LF line endings and Python 3.11–3.13. Run from the repository root.

```sh
cd studies/prospective
python3 -m unittest -q test_prospective.py
python3 history.py
python3 model_check.py
python3 report.py
python3 crosscheck.py
python3 stress.py
python3 corrections.py
python3 isolation.py
python3 coverage_curve.py
python3 draw_sensitivity.py
python3 tables.py --check
python3 viewer.py --check
```

Only `history.py` needs the original Git objects. For a zip archive or squash merge, skip that command or clone the [study branch](https://github.com/AmoghReddy45/veyl-foundry-lite/tree/foundry-prospective-workflows) with full history. Open [index.html](index.html) locally to inspect requests, patches, failure witnesses, question choices and policy comparisons offline. The page embeds JSON as data. It never runs submitted Python.

- [history.py](history.py) checks parent links, paths, contents and committer dates against the recorded session times. [cohort.py](cohort.py) rebuilds the prompt and source digests. The timeline checks consistency. They cannot prove what a person knew or independently attest to when a file was first published.
- [model_check.py](model_check.py) parses only the literal input axes and computes a second answer for each of the 3,998 combinations using standard Python. For example, it enumerates edge permutations for timetables and computes all-pairs distances for depot assignment. It models just the finite fixtures, assumes successful wiring and expected invariant flags, and shares the author's interpretation. It cannot validate the completeness of the exercise programs.
- [report.py](report.py) verifies both design commitments and the record manifest, reconstructs selection, checks roster identities and regenerates the CSV and summary in memory. [crosscheck.py](crosscheck.py) reads JSON only. It independently derives eligibility from the recorded visible observations, draws the sample, counts disagreeing pairs, enumerates policy choices and verifies paired effects and sign probabilities.
- [coverage_curve.py](coverage_curve.py) and [draw_sensitivity.py](draw_sensitivity.py) are exploratory. They do not select the audit. They quantify how much a single draw can miss. The unit tests compare the joint calculation with exhaustive subsets in small populations.

## Re-execute the saved patches

This path executes third-party and generated code. Inspect it first and use a disposable machine without sensitive data. The recorded environment was Apple silicon, macOS 26.7.4 and CPython 3.12.16. Live execution depends on macOS Seatbelt, the Python 3.12 library layout and Git. Network access is needed to install dependencies and fetch pinned public parents.

From `studies/prospective` run the following in a fresh shell.

```sh
set -eu
work=$(mktemp -d)
python3.12 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install -r requirements.txt
"$py" lab.py "$work"
"$py" design.py "$work"
"$py" measure.py "$work" replay
"$py" challenge.py --work "$work"
"$py" reference_check.py "$work"
"$py" stress.py --work "$work"
"$py" corrections.py --work "$work"
"$py" isolation.py --work "$work"
```

1. [lab.py](lab.py) fetches the 12 [commits](pins.json). It extracts regular files and directories from Git archives, restores the pinned toml-test fixture for TOML Kit and materializes two semver test links as copies. It verifies content digests and every selected upstream test identity, including four skips. The selection in `MODULES` is deliberately bounded. It is possible for an entire feature to be absent and the selected parent tests to pass.
2. [design.py](design.py) runs the unmodified package, an in-memory reference adapter and one deliberately faulty adapter per task. Every parent must fail the visible case. Each reference must match the separately specified example, and each mutant must match it while failing at least one reserved input. The controls exercise a specific fault per workflow. Their detection rate cannot estimate the natural frequency of mistakes.
3. [measure.py](measure.py) reconstructs the existing files using ordered line-range edits against the pinned snapshots. It checks the unified diffs byte for byte, compiles the modified files, repeats the visible check and all six probes, and compares the complete selection digest. A separate stage runs every remaining scenario and the selected pytest modules on fresh copies for each distinct qualified patch. Replay must match all outcomes, failing IDs and complete event digests. Missing tests, changed skips and collection errors invalidate the comparison.
4. [challenge.py](challenge.py) repeats 24 additional, separately specified API calls against parents, references and qualifying submissions. These literal checks were added during collection, before grading. The printed reference discrepancy for `yaml_manifest` is expected. [reference_check.py](reference_check.py) verifies a separate no-alias modification and verifies that the entire original manifest grid is unchanged.

5. [stress.py](stress.py) executes the later [exploratory audit](STRESS.md). It checks all observations and reproduces five reference discrepancies and two submission mismatches. [corrections.py](corrections.py) tests revised versions of the five affected adapters on their 1,156 original inputs and tests all 24 adapters against both sets of literal examples. The study continues to use the original frozen code. The sampling tab in the viewer shows expected misses for deliberately introduced faults. The separate agent-only curve has zero grid failures at every budget.

6. [isolation.py](isolation.py) repeats the two minimal shared-state checks on all six related submissions. On temporary copies of the two flagged patches it changes only hook-list copying or the lifetime of the alias memo entry. It checks for the expected behavior change, agreement on the previous grids and literal examples, and exact agreement with parent test outcomes.

Each [worker](../repositories/worker.py) gets a fresh interpreter, a temporary scratch area, restricted reads, no network access, CPU and file limits and an outer 45-second timeout. The harness checks that the import came from the working copy. Inputs within a stage share one process. Tests and candidates can share interpreter state. There is no hard memory cap or protection against an actively hostile submission manipulating the evaluator. Worker restrictions differ from the CLI generation sandbox.

## How to follow one session

Start with a row in [attempts.csv](records/attempts.csv). Open the matching session in [attempts](records/attempts) and use its workflow name to locate [the request and exercise](specs). To print the exact agent-facing text for any task, run the following from this directory.

```sh
python3 -c 'from cohort import agent, prompts; print(agent.prompt(prompts()["transfer_windows"]))'
```

The visible input is the first Cartesian product tuple in the declared axis order. [controls.json](controls.json) stores every expected output by zero-based index, a list of mutant differences and a six-index question pool. [boundaries.json](boundaries.json) contains the first question's coordinates and rationale. [scenarios.json](scenarios.json) provides the corresponding six inputs in plain JSON for the independent checker.

Look up the session ID in [selection.json](records/selection.json). A qualifying submission has a patch key, the SHA-256 of compact JSON containing its task name and exact diff. That key identifies six observations and one [audit file](records/audit). Its outcomes follow ascending grid index after removing the visible input and six questions. The corresponding workflow in [results.json](records/results.json) lists the 24 sampled indices. Audit files store the failure list and a digest of every test result. Overlay those failures on the [parent roster](parents.json) to reconstruct the full event map. [Additional API outcomes](records/challenge-results.json) use the same patch keys.

JSON hashing uses UTF-8, sorted keys, compact delimiters and literal Unicode. Numeric representations and booleans remain distinct. The byte manifest covers the record directory except the manifest itself and Finder metadata. These checks detect drift relative to the published objects. A mutable checkout is not an independent trust anchor.

## Why the comparison is paired

All rules see the same qualifying submissions and the same reserved decisions. Only the adaptive rules need to execute all six probes to select one. The accounting counts one expected answer per selected question per workflow and charges for candidate executions before deduplication. These are logical costs. Actual collection computes all observations once and reuses them. The longest-input rule takes the first maximum on a byte-length tie. For the randomized rules we average approval over their eligible choices exactly. Maximum disagreement uses the number of unordered pairs whose outputs differ, with a single category for all errors.

For each strategy, divide its wrong approvals by all eligible submissions in each task. Average tasks inside repositories, then repositories equally. Repeat for retained passes. The pooled false approval and rejection rates in the JSON instead condition on failing or passing the audit. A rejection can be evidence of a real failure in a probe omitted from the audit. The sign test uses non-tied repositories. The paired percentile bootstrap resamples repositories, preserving their tasks, attempts and shared outcomes. Both are descriptive with this small purposive panel.

With N remaining cases, f failures and b cases drawn uniformly without replacement, the probability of zero detections is `choose(N-f,b) / choose(N,b)`. Cap b at N. The coverage curve sums this probability over submissions with grid failures before regression checks. For the joint sensitivity, all submissions on one task face the same sample. For each subset A of submissions, exclude the union of failing inputs for submissions outside A. Count samples from the rest, then subtract counts for proper subsets of A to get exactly the detections in A. Convolve task distributions under independent uniform draws across tasks. This calculation includes regressions, counts repeated submissions and holds the model outputs and question choices fixed. It quantifies draw variation only. It never changes the primary seed.

## Collection and pending review

[design-lock.json](design-lock.json) lists source hashes, exact CLI flags, prompt hashes, timeout and the shuffled dispatch order. [cohort.py](cohort.py) calls the [CLI runner](../repositories/agent.py) in batches of three with independent history-free trees and copied environments. It provides the request, visible program and one expected output, including API names. The agent can inspect parent tests. Existing implementation files alone are eligible. Usage comes from completed CLI events. Cached input is a subset of input. Elapsed session seconds overlap. The hosted default model is unpinned. These records document generation without claiming deterministic resampling or absolute read isolation.

A new `cohort.py "$work"` run requires the exact signed-in Codex CLI, sends public code context and tasks to the hosted service, and spends allowance for 72 sessions. It is unnecessary for replay. Use separate scratch space and a disposable copy for any new experiment. The collection, selection and audit commands preserve existing records. For a new blind evaluation author fresh cases, publish a new design commitment, collect, run `measure.py "$work" select` with no existing receipt, publish the resulting receipt, and use its first commit SHA in a new draw file before running `measure.py "$work" audit`. Do not reuse this release as a blind benchmark.

```sh
python3 packets.py "$work/unreviewed"
```

This creates freshly randomized, unscored packets for distinct eligible patches and a separate coordinator key. Keep the key private. Packets omit model identity, automated outcomes, methods and expected answers. The public release permits lookup, so future reviewers should disclose prior exposure. No reviewer has adjudicated these cases. Any later review should preserve individual decisions, concrete witnesses, ambiguity and dissent separately from machine results.

The [licenses](licenses) directory preserves notices for upstream source included as diff context. Submitted patches are changes to those named projects for this study. None of the projects is represented as sponsoring or accepting these features.
