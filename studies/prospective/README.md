# What did 72 passing patches miss?

**The clearest failure was in the grader.** Three Codex sessions implemented query rotation in Requests. All three passed every original check. When we registered a response hook on the new request, one patch also changed the original. The frozen reference did the same. Using that reference alone on this later example would have accepted the shared state and rejected the two patches that kept the requests independent.

[Inspect the three diffs](records/attempts) · [Open the offline explorer after cloning](index.html) · [Detailed tables](TABLES.md) · [Reproduce the run](METHODS.md) · [Human review pending](#what-remains-unresolved)

## The prospective experiment

We authored **24 new feature requests across 12 public Python repositories**. Each request had three fresh Codex CLI sessions with five minutes each, a full parent checkout without Git history, one visible example and its exercise program. Requests and answer keys stayed out of the agent workspaces. There was no historical target patch. The codebases are public and potentially familiar. We cannot establish novelty in training data or guarantee agents never saw related code.

| Collection | Result |
|---|---:|
| Scheduled / finished / visible pass | 72 / 72 / 72 |
| Distinct task and diff combinations | 71 |
| One / two / three implementation files changed | 15 / 48 / 9 |
| Workflows with three multi-file patches | 19 of 24 |
| Sampled cases and selected upstream tests passed | 72 of 72 |
| Remaining grid, probes and additional API example also passed | 72 of 72 |
| Later exploratory stress example matched | 70 of 72 |

All sessions finished in 25.1–111.0 seconds with no transport retries, missing usage, timeouts or disallowed edits. Two sessions on `balance_query` produced identical diffs. We retain both in the main results. [Session records](records/attempts.csv) include usage and elapsed time. Across overlapping sessions we recorded 3,241.881 seconds, 307 shell commands, 6,911,716 input tokens including 6,245,862 cached tokens, and 108,296 output tokens. The hosted default model revision was unpinned.

### How the audit was sealed

1. We published the [protocol and design digest](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/6a4185413c8542824ef10543fb2b6141377cb007) **before the first session**. The [revealed design](design-lock.json) covers task code, control observations, parent rosters, runner settings, allocation and prompt hashes.
2. During collection we [committed a separate API check per workflow and the measurement harness](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/db0d90de4cfa764429bf1225520b4fe98573f266) before applying or grading any candidate diff. It exposed a YAML reference error. We preserved the original.
3. After collection we ran only the visible check and six possible probes. The [public receipt](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/8238b365c57968c54328c9c6df79b330fceab0f4) binds every submission, eligibility decision, probe output and policy choice. Its first commit SHA seeds the draw of 24 new cases per workflow. A Git commit makes the sequence auditable, without providing independent randomness.
4. We published the [complete primary record](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/d6964a0c42f74fe9be5a56737e953d11a58d75c1) before committing the [exploratory stress exercises](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/af586f920e6aa4c8e77c99c774d1590aa07f368c) and applying them to the submissions. The [history check](history.py) verifies the original objects and sequence.

The grid contains 3,998 inputs. Removing the visible example and six questions from each workflow leaves 3,830, including 576 sampled inputs. Across 71 distinct patches, we observed **11,401 reserved scenario outcomes** and **9,470 upstream test outcomes** excluding intentional skips. The pinned parent selection spans 1,580 passing tests and four skips. These are selected regression modules. They also pass on unchanged packages that lack the requested feature.

## Can disagreement buy a better test?

**No ranking is supported. Keep the fixed boundary.** We observed no disagreements among qualifying outputs on any of the six questions in any workflow. Adaptive rules always fell back to uniform selection. All seven policies approved all submissions, and every submission passed the reserved decision. There were zero failing submissions on which to estimate false approval conditional on failure.

| Strategy | Extra expected answers | Logical probe executions | Wrong approvals | Audit passes retained |
|---|---:|---:|---:|---:|
| Visible only | 0 | 0 | 0 | 72 |
| Fixed boundary, random or longest input, each | 24 | 72 | 0 | 72 |
| Random disputed or maximum disagreement, each | 24 | 432 | 0 | 72 |
| All six | 144 | 432 | 0 | 72 |

The prespecified effect was 0 percentage points. All 12 paired repository differences were zero. The bootstrap and leave-one-out ranges collapse to zero, and the sign test returns 1 with zero informative repositories. These numbers reflect a ceiling. They provide no evidence of equivalence. Repeated attempts and related grid cases cannot substitute for independent repositories. See [all five analyses](TABLES.md#adaptive-advantage-by-analysis) and the [independent JSON calculation](crosscheck.py).

### Does the sample catch known faults?

Each of 24 deliberately faulty adapters passed the visible example and failed somewhere outside the six questions by design. The fixed boundary caught 14, all six questions caught 17 and the reserved sample caught 19. Together the probes and sample caught 22. These controls are separate from the agent submissions.

In [transfer timing](specs/transfer_windows.py), ignoring cancellations changes only **3 of 317** reserved outcomes. A uniform sample of 24 has a **21.10%** chance of detecting that particular defect. This sample missed it. For [retry planning](specs/retry_ledger.py), the sample also missed a broken redirect reset. The [fault table](TABLES.md#what-do-the-controls-establish) shows each denominator and witness count. The full grids were designed to detect the seeded defects and carry no coverage guarantee outside those examples.

## Stress audit after the ceiling

After seeing the results and some submitted code, we wrote [24 additional exercises](stress_cases.py) with explicit answers, one for each workflow. We froze these before running them against the patches. **Two submissions diverged from these expectations.** The same checks against the original references produced five discrepancies. The exercises are exploratory and cannot estimate a population failure rate.

| Workflow | Submission observation | Original reference |
|---|---|---|
| [Requests query rotation](records/attempts/dispatch_query-2.json) | Session 2 shared a mutable hook list. Sessions 1 and 3 isolated it. | Shared the hook list |
| [YAML layering](records/attempts/yaml_layers-3.json) | Session 3 kept a nested list shared after loading. Sessions 1 and 2 isolated it. | Isolated the list |
| [TOML promotion](specs/config_promotion.py) | All three moved the last scalar without a terminal newline and produced valid TOML. | Reparse raised `InvalidNumberError` |
| [Release train](specs/release_train.py) | All three advanced `nightly.linux.9` to `nightly.linux.10`. | Restarted at 1 |
| [Retry ledger](specs/retry_ledger.py) | All three clamped a 4,500-digit decimal header to the limit. | Raised `ValueError` |
| [YAML manifest](specs/yaml_manifest.py) | All three omitted the reserved control key supplied through defaults. | Emitted `_carry` |

### Reproduce the hidden state changes

On the [second Requests patch](records/attempts/dispatch_query-2.json), the last value below is 1. The API call targets only the rotated request.

```python
from requests import Request

original = Request("GET", "https://hub.test/a").prepare()
rotated = original.rotate_query([])
rotated.register_hook("response", lambda r: r)
print(len(original.hooks["response"]))
```

On the [third PyYAML patch](records/attempts/yaml_layers-3.json), the final list contains 1. The loaded mappings originally had the same values on all three patches.

```python
import yaml

data = yaml.safe_layers("a: &ref {v: []}\nb: *ref")
data["b"]["v"].append(1)
print(data["a"]["v"])
```

[Controlled interventions](isolation.py) copied the hook lists or removed a completed entry from the alias memo on disposable copies. The two changes eliminated the observed coupling. Across both tasks, the modified copies passed the extra checks, all **270** original inputs and the selected regression tests. [Before and after observations](isolation.json) preserve the comparison. The submitted diffs and original decisions are untouched. The changes isolate mechanisms and have not been reviewed as production fixes.

### Validate the grading code itself

A separate [finite calculation](model_check.py) reproduces all 3,998 original expected outputs without importing the projects. It cannot reveal behavior the exercise omits. Even the first extra API example exposed the YAML manifest adapter emitting aliases for nested lists. The later stress test found another issue in the same adapter.

Across the 48 extra examples, mechanically substituting original reference outputs for literal expectations would have reversed **12 individual decisions** on examples where the reference returned a value. Eleven matches would have been rejected and one mismatch accepted. Two reference exceptions would have left six further comparisons without answers. This is a [counterfactual](corrections.json) relative to the stated interpretations, with repeated patches and no human labels.

[Five revised adapters](corrections.py) address the six discrepancies. We confirmed the original 1,156 inputs on the affected workflows still match. The resulting 24 adapters match all 48 additional expectations. An independently prepared environment reproduced the submitted diffs, outcomes, controls, corrections and interventions.

## What remains unresolved

- **Human adjudication is pending.** The Requests wording may imply broad independence or only protection of ordinary input and headers. The YAML requirement may apply to updates during merging or also to mutations after loading. Exact answers reflect the broader readings. [Masked packets](packets.py) contain no automated verdicts. No reviewer was contacted.
- **Scope is bounded.** This is one hosted configuration on 12 deliberately selected projects. Explicit API requests and runnable examples reduce discovery difficulty. Most patches changed multiple files, but file count is a poor proxy for task difficulty. No claims about deployment readiness, maintainers or general agent performance follow.
- **Exposure is procedural.** We disabled memory reads, apps, web search and further agents and supplied fresh trees. The sandbox does not attest to perfect read isolation. Released tasks are retired. A new evaluation needs new requests.
- **Next design change.** Calibrate difficulty on a separate development panel. Require distinct fault families and cross-call state checks, include underspecified cases for abstention, then freeze fresh workflows and literal expectations with independent reviewers. The present study cannot show that adaptive test selection is worth its execution cost.

Start with the [replay guide](METHODS.md), [raw CSV](records/attempts.csv), [frozen protocol](PROTOCOL.md) or [machine-readable decisions](records/results.json).
