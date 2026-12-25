# Workflow pilot 1 · method and replay

The [frozen protocol](PROTOCOL.md) and [locked scoring functions](design.py) specify the comparison. Open [index.html](index.html) locally to choose a test and trace a decision back to the exact code and public tool output. No network access is needed.

## Three levels of reproduction

### 1. Recompute decisions without executing model code

From the Foundry Lite root on Python 3.11 or later. These commands use only the Python standard library. They read model responses as data.

```sh
python3 -m unittest discover -s studies/workflows -p test_study.py -v
python3 studies/workflows/analyze.py
python3 studies/workflows/crosscheck.py
python3 studies/workflows/audit_check.py --check
python3 studies/workflows/tables.py --check
python3 studies/workflows/viewer.py --check
```

[analyze.py](analyze.py) verifies the locked files, inventory and canonical JSON digests. It reconstructs the solver and reviewer prompts, checks seed/turn order, extracts the final source, verifies public eligibility and recomputes the selection distribution before scoring. [crosscheck.py](crosscheck.py) separately enumerates question choices and counts disagreeing pairs directly. It imports the task definitions. It does not import the strategy, reference or analysis functions. Both calculations consume the same recorded observations.

### 2. Rerun every saved submission

Use a trusted copy on macOS with Python 3.12. Inspect the submitted code and [execution boundary](execute.py) first. This executes model-generated code. Prefer a disposable environment without secrets. The worker requires macOS Seatbelt, installs a default-deny profile at startup and checks that the experiment source is unreadable. It permits Python runtime and system library reads, denies network and filesystem writes, and limits CPU time and open files. There is no hard memory quota. A fresh process handles each example. The local software boundary is insufficient for hostile submissions. There is no fallback to unconfined execution.

```sh
python3 studies/workflows/replay.py studies/workflows/records
```

The command runs all visible interactions, including rejected first attempts. It hashes the chosen question distributions with the pool outputs before invoking audit cases. It then compares the reconstructed records to [selection.json](records/selection.json) and [audit.json](records/audit.json). A different interpreter may change exception messages. A mismatch fails verification. The process never asks a model to regenerate an answer.

### 3. Sample a new cohort on the same tasks

Use an Apple silicon Mac with the two compatible local model directories listed in [environment](records/environment). Check all file digests for the same weights and tokenizer. The recorded versions were Python 3.12.16, MLX 0.33.0 and mlx-lm 0.32.2. The engine loads local files with remote code disabled. It makes no API calls. Model files are outside this repository.

```sh
python3.12 -m venv .venv-workflow
. .venv-workflow/bin/activate
python -m pip install mlx==0.33.0 mlx-lm==0.32.2
models=/path/to/local-model-directories
run=$(mktemp -d)
for stage in review Qwen3.5-9B-4bit Qwen3.5-27B-4bit
do
  python studies/workflows/collect.py "$stage" --models "$models" --out "$run" || exit 1
done
python studies/workflows/replay.py --record "$run"
python studies/workflows/analyze.py --record "$run"
python studies/workflows/crosscheck.py "$run"
```

The [collector](collect.py) preserves complete raw responses, final source, per-turn feedback, seed, generation time and token counts. Completed IDs are skipped on resume. Seeds alone do not guarantee identical GPU output. Repeating these cases is replication on known tasks. Future unseen evaluations must replace all eight workflows.

## What was hidden and when

The local freeze commit was `ed3c596a13f7f60c8e279ce0e91ef433c4af0f5f`, recorded before inference. Its tree was `a9c20aa4464fbd4e23180063ccddfbc3c9b33e2a`. The public history was assembled for release after the run. The [lock](lock.json) covers policies, manual traces, evaluator code, prompts, generation settings and the primary decision rules. It does not cover the reporting scripts written during collection. The hashes and Git metadata detect changes against those records. They provide no external timestamp attestation.

1. **Blind review.** A 27B model in its own process answered each six-case audit from a new context, before either solver ran. Its prompt had the policy and audit inputs only. It could not see public examples, candidate identities or outputs, pool cases or answer keys. There was no feedback or second try. [Raw reviews](records/review) include the parsed answers and prompt hashes. Six independent cases share one review prompt per workflow.
2. **Submissions.** The 9B and 27B agents processed the tasks in [fixed order](workflows.py). Model weights were reused within a stage. The conversation and sampling seed were reset on each attempt. There was no cross-attempt transcript, filesystem tool or retrieval. Both agents saw the same policy, function interface and two visible examples. The tool ran the two inputs and returned outputs or error messages on a failed first turn. The final submission alone determined eligibility. The 900-token cap includes all generated text. The harness extracts the first fenced block, or the entire response if unfenced, without repairing the code. These are actual model submissions in a constrained test-and-revise loop.
3. **Question choice.** [replay.py](replay.py) groups survivors by workflow. Only the ordered question inputs, fixed index and unlabeled output vectors are used for selection. No model names or reserved answers are passed into the policy. One chosen question applies to the entire group. All six outputs are measured to compare strategies on the same data. The results table reports how many extra executions a deployed strategy *would* need. This excludes public checks, the common audit and independent validation. The question budget measures answer count. There is no measurement of human review time or equal GPU cost.
4. **Audit.** [Literal traces](traces.json) hold two arrays per workflow in question and audit order. Independently computed [executable rules](reference.py) reproduced the complete table before sampling. They have the same author and can share a misunderstanding. The automatic review adds a blind cross-check, with a model-family dependence on the agents. The primary audit uses the executable rules exactly as frozen. The agreement-only analysis removes any disputed or unavailable third answers before recomputing pass status. There is no human gold standard.

## How to read the files

- [attempts.csv](attempts.csv) contains one row per scheduled attempt. Every strategy column is an approval probability. Public failures are rejected by every strategy and have an untested audit. The last-turn error column distinguishes incomplete execution or bad return shape from a completed wrong answer. Audit and question miss lists use one-based labels. [Raw attempt files](records/attempts) are named by the opaque ID.
- [workflows.csv](workflows.csv) counts expected wrong approvals by workflow. Empty cells indicate no qualifying submission. A source is distinct if its extracted text differs. An output pattern includes all six pool responses, including recorded errors. The selector groups all errors into one missing-output category for counting differing pairs. A missing output cannot satisfy a test.
- [results.json](records/results.json) contains primary, agreement-only and exact-source-deduplicated analyses. It also records automatic review disagreements, error types by stage, model usage, per-workflow decisions and costs. JSON indices start at zero. A missing denominator has a null rate. The [manifest](records/manifest.json) contains SHA-256 digests of canonicalized JSON objects.
- The viewer embeds the same evidence, including code as inert text. Rebuild derived files with `python3 studies/workflows/tables.py` and `python3 studies/workflows/viewer.py`.

## Statistical interpretation

Within each workflow, divide expected approvals of audit failures by all public passers. The primary result averages the fixed-boundary rate minus the disagreement rate across eligible workflows. Positive points favor disagreement. This rate differs from the conditional probability of approval *among audit failures*, also reported. Denominators for false approval and rejection of audit passers use the corresponding audit groups among public passers. Public failures have no audit label. An audit passer that fails a question may still be defective.

The tied-choice probabilities are calculated with rational arithmetic before reporting. The paired bootstrap resamples whole eligible workflows 20,000 times using seed 9137 and reports the 500th and 19,500th sorted draws. The exact sign test doubles the smaller binomial tail and excludes zero differences. With no non-ties its reported value of 1 is a convention. The leave-one-out range tests sensitivity to individual workflows. The predeclared decision threshold is in [PROTOCOL.md](PROTOCOL.md). All other comparisons and diagnostics are descriptive. In particular, the all-six diagnostic consumes six answers. It provides a ceiling on detecting these audit failures through this pool. It can also reject additional audit passers.

These cases are synthetic. A small collection of hand-authored tasks is not a representative sample of software engineering. An interval from eight or fewer workflows cannot resolve model-family dependence, shared tooling, limited coverage of each specification or training overlap. A flat bootstrap when all observed differences tie does not establish equivalence.
