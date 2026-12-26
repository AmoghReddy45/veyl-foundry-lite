# When passing the tests gives the wrong signal

**Seven repairs passed all 114 Rich tests but rejected a required keyword.** In attrs the audit rejected three repairs that matched the reference on 360 public cases. Just naming the arguments in ten test calls to private helpers cleared every failure. Both findings survived replay on fresh checkouts.

[Explore the patches offline](index.html) · [18 full-checkout sessions](agents/attempts.csv) · [48 paired local trials](records/attempts.csv) · [Protocol](PROTOCOL.md) · [Replay](METHODS.md) · [Pending human review](REVIEW.md)

## Two cases worth inspecting

### Rich accepted a patch with the wrong API

The request explicitly says to expose `chop_cells(text, width)` and remove `max_size` and `position`. On [seed 15400](records/evaluation/rich-15400.json) the agent handled the display width but left the old argument name. The visible example calls by position. So do the relevant upstream tests.

```python
chop_cells("A界B", 3)        # ["A界", "B"]
chop_cells("A界B", width=3)  # TypeError on 7 of 8 local patches
```

The prespecified sixth probe uses `width=4` on a different string. The disagreement rule selected it because exactly one local solution, [seed 15406](records/evaluation/rich-15406.json), accepted the call. A [second diagnostic](rich_diagnostic.py) checks the signature, binding of both old and new names and the two calls above. It uses the task contract directly. [All three Codex patches also passed](rich_diagnostic.json). This diagnostic was written after observing Q6. It helps explain the mismatch and supplies no independent estimate of the selector's advantage.

### attrs rejected three patches for the same private argument position

All three Codex submissions passed every prespecified probe and failed nine upstream tests apiece. The new tests supplied a flag positionally to two private helpers. Each agent put that flag last. The specification described the behavior of the public decorators and did not prescribe the private parameter order. Rewriting only those calls with the upstream parameter names cleared the failures on all three patches. The parent continued to fail 14 tests. The [full sensitivity analysis](ATTRS.md) separates this observation from the original score.

**Treat upstream failures as evidence requiring interpretation.** Neither diagnostic changes the frozen grades. Human review is pending. We have no basis for claiming that any submission is correct on all inputs.

## What was measured

We selected six historical changes with multi-file implementations and maintainer-authored tests. For each, the parent fails the supplied visible check and the accepted implementation passes it. The reserved suite includes every changed Python test module on the target revision. One attrs test is skipped consistently. [Test names](tests.json) and [control results](controls.json) are pinned. The accepted changes also pass when projected through the localized agent's restricted editor.

| Change | Implementation files | Reserved nodes | Parent failures | Local visible → audit¹ | Codex visible → audit² |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Click](https://github.com/pallets/click/commit/831c8f0948af519e45b90801d7430ff25451f972) · command and option suggestions | 4 | 642 | 7 | 3 → 0 | 3 → 3 |
| [Marshmallow](https://github.com/marshmallow-code/marshmallow/commit/2fc8207da9cf0cf1d9b9b4ab76d4d0478b588325) · multi-field validator dispatch | 2 | 257 | 1 | 0 → 0 | 3 → 3 |
| [Jinja](https://github.com/pallets/jinja/commit/35e8f0a09dd7c496de19b5b0ecc22e820fbe9b0b) · required blocks across parser, AST and compiler | 3 | 27 | 6 | 0 → 0 | 3 → 3 |
| [Python-Markdown](https://github.com/Python-Markdown/markdown/commit/b97b56cb3d65b46eb976ef69c8718fc8de431b69) · valueless attributes through serialization | 4 | 27 | 12 | 1 → 0 | 3 → 3 |
| [Rich](https://github.com/Textualize/rich/commit/59b1aca63bf9ec69ada93af960d8b2a7bd920477) · cell width and wrapping | 2 | 114 | 4 | 8 → 8 | 3 → 3 |
| [attrs](https://github.com/python-attrs/attrs/commit/6e3786c599279f24e91b0d57ef448f7a85d7a69f) · inherited keyword-only fields | 2 | 268 | 14 | 0 → 0 | 3 → 0 |
| **Total** | **17** | **1,335** | **44** | **12 → 8** | **18 → 15** |

¹ Qwen3.5 27B 4-bit, eight seeds per task, 2,048 generated tokens per turn and up to two turns. The model received relevant numbered source excerpts, a replacement tool and visible feedback. Every qualifying patch changed multiple files. The study measures localized implementation.

² [Codex CLI](AGENT.md), three fresh sessions per task with 300 seconds each. Each agent had the complete public parent checkout, including existing tests, and had to locate the relevant code. All 18 sessions completed and produced distinct multi-file patches. The runner recorded 125 shell commands and 31,397 output tokens in total. The [service usage](agents/results.json) includes cached context. The hosted model revision is unpinned. Different tools, inputs, sampling and budgets prevent a model ranking.

## Does a larger response budget help?

Two independent development repositories set the [response limit](CALIBRATION.md) before held-out inference. Every seed starts with a common sampled prefix. The short arm truncates at 900 tokens. Divergent feedback gets a separate second turn. [Reference edits](sizing.json) require 301–945 tokens with the supplied edit format. The Rich and Markdown examples exceed 900. All six fit within 2,048.

| Per-turn limit | Max turns | Responses at limit | Output tokens charged | Qualified | Passed reserved suite |
| --- | ---: | ---: | ---: | ---: | ---: |
| 900 | 2 | 20 / 93 | 52,615 | 12 / 48 | 8 / 48 |
| 2,048 | 2 | 3 / 93 | 65,765 | 12 / 48 | 8 / 48 |
| 2,048 · exploratory | 4 | 3 / 161 | 113,761 | 17 / 48 | 8 / 48 |

**More space reduced cap hits without increasing qualification.** The same 12 seeds qualified under both two-turn limits. Two of those seeds produced different Click patches across budgets. The same eight passed the audit. There were no gains or losses in either paired endpoint. With all six repository differences zero, the empirical bootstrap collapses to zero. This cannot establish equivalence on new tasks.

**More attempts increased visible success.** Two extra rounds added four Markdown qualifiers and one Click qualifier. All five failed upstream tests. The exploratory change in qualification was +10.42 percentage points across six repositories, with a 95% repository bootstrap range of 0 to +27.08 points and two-sided sign p = 0.5. This intervention was specified after seeing two public trials. The overlapping arms must never be added together.

**A focused edit was cheaper.** For the 26 extended second-turn patches that compiled but errored or returned the wrong result, we compared [two third turns](incremental/results.json) with the same seed and ceiling. A full rewrite consumed 16,145 output tokens and 109,624 input tokens. Editing the working copy consumed 4,753 output tokens and 79,389 input tokens, a 71% reduction in generated tokens. Each qualified three. Only [one incremental Click repair](incremental/attempts/click-15000.json) passed the upstream audit. Fifteen incremental responses were invalid. This separate exploratory check changed both the edit interface and the prompt history. One additional audit pass cannot establish superiority.

## Which extra test is worth buying?

For each repository, the reviewer can obtain one expected answer and reuse it across all its eligible submissions. The question pool and boundary choice were fixed before held-out inference. An adaptive strategy first needs every submission's output on all six questions. All choices were saved before executing candidate audits. The accepted upstream implementation supplies the expected answers. The probes and audit can exercise similar requirements.

The primary comparison has **12 qualifying local patches from three repositories**. Four fail the audit and eight pass it. A wrong approval here means accepting an audit failure. Retained means accepting an audit passer. These labels inherit the limitations in the examples above.

| Strategy | Wrong approvals ↓ | Audit passers retained ↑ | Answers | Probe executions |
| --- | ---: | ---: | ---: | ---: |
| Visible only | 4 | 8 | 0 | 0 |
| Fixed boundary | 2 | 8 | 3 | 12 |
| Uniform random | 1.83 | 6.83 | 3 | 12 |
| Longest program | 2 | 8 | 3 | 12 |
| Random among disputed questions | 1 | 1 | 3 | 72 |
| Maximum disagreement | 0.50 | 1 | 3 | 72 |
| All six | 0 | 1 | 18 | 72 |

The fractional counts average exactly over ties and random draws. Disagreement catches two extra failures on Click. On Markdown there is only one qualifying patch. The rule falls back to a uniform choice and misses it half the time. On Rich it rejects seven audit passers, all with a verified `width=` mismatch.

Weighting repositories equally, the fixed rule minus maximum disagreement is **+5.56 percentage points** in wrong approvals per eligible patch. The 95% paired bootstrap range is −50.00 to +66.67 points. Leaving out one repository gives −25.00 to +33.33 points. There is one win, one loss and one tie, with two-sided sign p = 1. Exact-patch deduplication changes nothing. Restricting to the two repositories with actual disagreement gives +33.33 points. On the four-turn sample the direction reverses to −3.33 points.

In the separate Codex cohort every one of 108 probe outputs matched the reference. All seven strategies accepted all 18 patches and missed the three attrs rejections. Requiring the [pre-change test modules](ATTRS.md#the-older-tests-also-disagree) to pass instead would reject eight patches that passed the updated tests.

**Keep the fixed boundary default.** The prespecified switch criteria failed. Use disagreement to identify cases for inspection. The Rich example shows why the number of retained audit passers alone can reward an incomplete test suite. Both post-hoc diagnostics are excluded from the primary estimates.

## Audit trail and limits

- From the repository root, run `python3 studies/repositories/analysis.py`, `python3 studies/repositories/agent_audit.py` and `python3 studies/repositories/check.py`. The [full procedure](METHODS.md) includes live replay, the working-copy extension and resampling. The portable checks use only the standard library.
- [Local results](records/results.json) · [Codex results](agents/results.json) · [Local selections](records/selection.json) · [Codex selections](agents/selection.json) · [Question programs](questions.json) · [Source pins](pins.json) · [Licenses](licenses)
- The six changes were selected deliberately and may appear in pretraining data. The agents received no target checkout or reserved feedback. These public cases are retired from future blind use. There is no claim of training novelty, field performance or maintainer endorsement. The 48 paired seeds and 18 hosted sessions represent six workflows. Repeated measurements share a codebase and often the same failure mode.
- The [review queue](REVIEW.md) covers all 40 distinct multi-file patches that passed the visible checks across the primary and exploratory runs. Packets withhold attribution and machine decisions. No human reviewer has signed off. The results concern the selected modules and explicit behaviors. They do not cover every repository test or guarantee general correctness.
