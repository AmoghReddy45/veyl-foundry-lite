# How to audit the repository study

Start with the [protocol](PROTOCOL.md), the [budget rule](CALIBRATION.md) and the [exploratory extension](continuation.json). The [results](README.md) distinguish visible success from passing every reserved test in scope. Human adjudication is pending.

## Recompute the measurements offline

From the Foundry Lite root, run these commands with Python 3.11–3.13. No dependencies, model, network or execution of generated code are needed.

```sh
cd studies/repositories
python3 -m unittest -v test_repositories.py
python3 analysis.py
python3 stateful.py
python3 agent_audit.py
python3 rich_diagnostic.py
python3 attrs_diagnostic.py
python3 parent_tests.py
python3 check.py
python3 viewer.py --check
```

- [analysis.py](analysis.py) verifies the frozen file hashes and calibration, checks ordered IDs, shared prefixes, usage, stopping conditions, feedback and selection dependencies, then recomputes [results.json](records/results.json) and [attempts.csv](records/attempts.csv). Arm rows overlap. They are observations on the same scheduled trials.
- [check.py](check.py) independently reconstructs eligibility, pairs, choices and expected acceptance by enumeration. It imports no other study module. It checks actual failing node IDs against [tests.json](tests.json). Both analysis paths use the same saved observations.
- The [viewer](index.html) reads embedded data and renders model text inertly. To inspect the precise response at a given turn, start at [evaluation](records/evaluation), follow the turn's zero-based `stream` index into `streams`, and use `prefix` when the short arm truncated the response. The [continuations](records/continuation) record additional replies only. Each is bound to its original pair.
- JSON digests use UTF-8, sorted keys, no spaces, literal Unicode and SHA-256. File locks hash the actual bytes. The patch identity is the canonical hash of `[job_name, unified_diff]`. This deduplicates identical edits. Semantically identical rewrites can have different hashes. [selection.json](records/selection.json) binds to all trial records and [audit.json](records/audit.json) binds to that selection. These are integrity checks. The local design commits were made during the experiment and published later. No independent timestamp or externally registered protocol is claimed.

## Replay saved responses in fresh checkouts

Use Git and a trusted, disposable macOS environment with Python 3.12. The measured system used Apple silicon, macOS 26.7.4 and CPython 3.12.16. Run from `studies/repositories`. The first two steps that install or fetch data need network access. Use a fresh working directory to avoid cached snapshots.

```sh
work=$(mktemp -d)
python3.12 -m venv "$work/venv"
py="$work/venv/bin/python"
"$py" -m pip install -r requirements.txt
"$py" runtime.py "$work" --download
"$py" feasibility.py "$work"
"$py" evaluate.py "$work"
"$py" stateful.py --work "$work"
"$py" agent_audit.py --work "$work"
"$py" rich_diagnostic.py --work "$work"
"$py" attrs_diagnostic.py --work "$work"
"$py" parent_tests.py --work "$work"
```

This executes untrusted model-generated patches. Inspect the [worker](worker.py) and [runner](runtime.py) first. Use a machine without sensitive data. The worker starts with isolated Python, installs a default-deny macOS Seatbelt profile, checks that the grader source is unreadable and verifies the package import path. It can read its checkout, interpreter and dependency paths, write to scratch and discard output via `/dev/null`. It has no network allowance. There are CPU, file and subprocess wall-time limits. There is no hard memory quota. Candidate and test code share an interpreter within each run. This harness is intended for these recorded samples and offers no protection against a determined adversary. Live execution fails closed where the sandbox is unavailable.

1. [runtime.py](runtime.py) fetches each [pinned target](pins.json) and checks its first parent. Snapshots exclude Git history and symlinks. The public check and each probe run in new processes against the parent with only the indicated source edits. No upstream tests are included in these trees.
2. [feasibility.py](feasibility.py) extracts upstream edits contained in the allowed windows, encodes them in the same line-replacement format as the agent and checks them against the public example, all six probes and the full reserved roster. [Omitted ranges](feasibility.json) use zero-based half-open parent and target spans. They include whitespace in Jinja, example code in Rich and documentation in attrs. This post-design diagnostic ran during inference without feeding anything back to the model.
3. [evaluate.py](evaluate.py) verifies the parent and repaired controls, regenerates all visible conversations and applies every submitted edit, including failures and partial responses. Then it recalculates all six probe outputs per unique public passer, saves choices in a temporary directory, runs the reserved suites and compares both files to the release. Different exception text, missing tests, changed skips, suite collection errors and mismatched observations stop replay. No model is needed.
4. The reserved suite grafts the target's tests directory onto edited parent production code, with pytest plugin autoload and project-level configuration disabled. It runs every changed Python test module in that commit. Test fixtures can also change. Markdown includes two changed non-Python fixtures. The audit omits untouched suites, type stubs, formatting, documentation and performance. A correct result here means agreement on this finite set. An extra probe rejection may uncover behavior those tests omit.

## Collect a new sample separately

The jobs and keys in this release are retired from future blind evaluation. To reproduce only inference with the same development sample, continue from the fresh environment above. Use a separate Python 3.12.16 environment for MLX. Supply a local `Qwen3.5-27B-4bit` folder under the chosen model directory. [model.json](records/model.json) lists the exact digests and versions. The optional [sizing check](sizing.py) measures the projected edits including their terminator, without special tokens. These lengths demonstrate feasibility at a ceiling. They do not bound the shortest possible solution.

```sh
python3.12 -m venv "$work/mlx"
ml="$work/mlx/bin/python"
"$ml" -m pip install mlx==0.33.0 mlx-lm==0.32.2 tokenizers==0.23.3
models=/path/to/local-model-directories
"$ml" sizing.py "$work" "$models/Qwen3.5-27B-4bit/tokenizer.json"
mkdir "$work/records"
cp -R records/model.json records/development "$work/records/"
"$ml" collect.py "$work" "$models"
"$ml" extend.py "$work" "$models"
"$ml" stateful.py --work "$work" --generate "$models"
"$py" evaluate.py "$work" --record
"$py" analysis.py "$work/records" --record
"$py" check.py "$work/records"
"$py" stateful.py --work "$work" --record
```

Use [collect.py](collect.py) with `--dev` in a separate empty run if you want to repeat the budget calibration. The shipped lock includes development timing. Regenerating development data requires a new lock. Use a disposable copy of the study, retain its original lock and controls separately, and run `study.py "$work" --freeze` there with those two output paths vacant before starting evaluation. Generation can vary with hardware and numerical kernels. The reproducibility claim concerns replay of the recorded submissions.

## Two exploratory checks

[Working-copy repairs](stateful.json) branch off the second extended turn whenever an applied edit returned the wrong result or raised an exception. One fresh prompt contains the same regions in the edited source with remapped line numbers plus the latest public feedback. Compare that single incremental repair with turn three of the full-rewrite trajectory at the same seed and cap. Both results are scored against the original parent. The intervention changes prompt content and length as well as edit semantics. It was chosen after inspecting public errors. Its [matched outcomes](incremental/results.json) never enter the primary comparison.

The [Codex cohort](AGENT.md) uses fresh sessions on complete public parent checkouts. [agent.py](agent.py) generates the visible check and request and saves only the final edits, session status, aggregate event counts and usage. The runner omits the reference checkout, historical Git data and our scoring files from each supplied working copy. A successful CLI exit alone never earns credit. [agent_audit.py](agent_audit.py) reconstructs each final submission from parent-relative replacement operations, verifies the unified diff, then uses the same public and reserved workers. The observed task is closer to repository work than the localized prompt. Time, model, available tests, tools and context all change together.

To sample new Codex sessions, the command below uses the authenticated CLI and can consume a substantial usage allowance. It requires the exact CLI version in [agent.json](agent.json) and the earlier fresh replay environment. Run it only with appropriate account permission. The checkout is disposable. The CLI workspace-write sandbox is distinct from the stricter evaluation worker. A new hosted run can produce a different patch.

```sh
"$py" agent.py "$work"
"$py" agent_audit.py --work "$work" --record
"$py" check.py --agents "$work/agents"
```

The JSONL events are temporary. Transport errors before a tool action may leave private diagnostic files under the work directory. No raw sessions, private diagnostic files, account IDs, model reasoning or authentication data are released. The [saved submissions](agents/attempts) suffice to regrade each final filesystem change. Replaying past tool calls or reconstructing every model decision is outside the evidence available here.

## How the comparisons work

A public pass requires an applied source change, successful compilation and exact structured output from the visible program. Invalid edits, exceptions and incorrect results all count against the scheduled yield. The first public pass stops a trajectory. We never choose among several passing patches for a seed.

The two-turn comparison uses common generated prefixes, with separate second-turn streams only after the histories diverge. The per-arm token cost charges a shared stream to both arms as if run alone. Physical inference totals count a sampled stream once. The continuation includes the extended trajectory and up to two more repairs. Development costs are excluded.

The seven [decision rules](policies.py) operate on the same accepted patches in each arm. Six available probes are defined per repository in [questions.json](questions.json). The boundary rationale was written with the task. Uniform draws and ties are integrated exactly. In the absence of any disagreement the adaptive rules select uniformly over all six. Expected wrong approvals count upstream failures accepted by a rule. Retained approvals count accepted upstream passers. The denominator for the primary paired policy difference is all eligible submissions in each repository. The denominator for the separate false approval rate is only those failing the audit. Empty rates are null. Singletons remain in the primary analysis.

Costs are per-policy requirements before deduplication, with each answer reused across patches for a repository. The experiment measures all probes to compare the rules retrospectively. Fixed and uniformly random probes would need just one execution per submission. Adaptive policies need all six executions but buy one expected answer. The six-answer rule is a higher-cost diagnostic. An upstream implementation provides the answer key in this study. No human work times or dollar savings were measured.

All paired tests use repository-level differences. Given six non-tied repositories, the smallest two-sided sign-test p is 0.03125. Five or fewer non-ties cannot clear 0.05. Bootstrap ranges with so few clusters are descriptive and can collapse to a point. The code reports ties, leave-one-out ranges, a distinct-patch sensitivity and the subset where outputs actually split. The repository selection is purposive and public history may be present in training data.

## Provenance

The source snapshots come from the repositories and exact revisions in [pins.json](pins.json). Each submitted patch is a proposed modification of its corresponding parent. [licenses](licenses) contains each project's license text, including the Marshmallow notice. Two separate repositories, Packaging and python-dotenv, supplied only the development tasks. This release contains no weights or private customer tasks. There is no claim that upstream maintainers reviewed any of these submissions.
