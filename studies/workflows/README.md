# The extra test that won by accident

**Keep the fixed boundary test.** We gave two local coding agents eight new workflows. Of 48 submissions, 17 passed their visible tests. Four of those failed on separate audit inputs. Choosing one extra test by maximum disagreement appeared to improve on a fixed boundary test by **2.38 percentage points**. The entire advantage came from a workflow with only one surviving submission. There was nobody to disagree with.

[Open the offline explorer](index.html) after cloning · [All 48 attempts](attempts.csv) · [Paired workflow results](workflows.csv) · [Frozen protocol](PROTOCOL.md) · [Replay instructions](METHODS.md)

## Reproduce the apparent win

In the explorer, select **Workshop seating**. One agent passed the public cases. The policy seats groups in an available room of five, in queue order, skipping groups that do not fit. The fixed test Q1 asks whether a small group can fill one remaining seat. The submission handles that.

Now select **Q5**. Group 4 fills the room with five people. Groups 3, 1 and 2 queue for three, one and two seats respectively. Group 4 cancels. The correct result is `[4, 4, 2]`. Four seats are occupied, the seated group IDs sum to four, and group 2 is still waiting. The [submission](records/attempts/65dba1e199811a44.json) removes elements while iterating over the original queue length. It raises an index error. Three separate audit inputs also produce an index error.

All six questions have zero disagreeing pairs. The frozen rule averages uniformly over ties. Only Q5 catches this submission. That gives a one-in-six chance of catching it, spread over seven eligible workflows. **1 ÷ 6 ÷ 7 = 2.38 percentage points.** Remove seating and the advantage is zero.

## What changed at the same answer budget?

Each of the seven workflows with a visible passer gets one additional answer. One question applies to all qualifying submissions in that workflow. Counts are expected values across random choices and tied maxima. The mean wrong rate is the fraction of visible passers approved despite a separate audit failure, averaged equally across eligible workflows. It differs from pooling all 17 submissions.

| Strategy | Extra executions | Answers | Approved | Wrong approvals | Mean wrong rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| Visible only | 0 | 0 | 17 | 4 | 23.57% |
| Uniform random | 17 | 7 | 16 | 3 | 18.45% |
| Fixed boundary | 17 | 7 | 15 | 2 | 17.14% |
| Longest input | 17 | 7 | 17 | 4 | 23.57% |
| Random disputed | 102 | 7 | 14.83 | 1.83 | 14.76% |
| Maximum disagreement | 102 | 7 | 14.83 | 1.83 | 14.76% |
| All six questions, diagnostic | 102 | 42 | 13 | 0 | 0.00% |

Every strategy retained all 13 audit passers. The fixed test approved two of four audit failures (50%). Maximum disagreement approved an expected 1.83 of four (45.83%). That small difference required six times the candidate executions under the specified cost model. Random selection among disputed questions produced the same decisions in expectation. Running the entire pool caught all four errors, using six times the answer budget.

**One workflow improved, none worsened, six tied.** The paired 95% workflow bootstrap interval was 0.00 to 7.14 points. The exact two-sided sign test had one informative pair and p = 1.00. Leaving out each workflow in turn gave 0.00 to 2.78 points. Counting identical source files once made no difference. The predeclared threshold for switching strategies was missed. Seven eligible workflows, four observed failures and a single non-tie provide little precision. A tie here does not establish equivalence.

## Where the four failures came from

| Submission | What went wrong | Fixed boundary | Maximum disagreement |
| --- | --- | --- | --- |
| [Workshop seating](records/attempts/65dba1e199811a44.json) | Removing from a queue while scanning its old length can crash. | Misses | Catches with probability 1/6 |
| [Parcel routing](records/attempts/1c6ece4d6c974c05.json) | Route enumeration requires at least one intermediate node and ignores edge removal. | Catches | Catches |
| [Contest scoring A](records/attempts/24f0688b4e0fe66a.json) | Computes a trimmed list, then ranks using the original scores. | Catches | Catches with probability 1/2 |
| [Contest scoring B](records/attempts/4e3887bae9ed2eac.json) | Restores a withdrawn round and drops the highest score when trimming. | Misses | Catches with probability 1/2 |

Only routing and contest scoring had any differing pool outputs. In contest scoring, Q2 catches the withdrawal problem and Q5 catches the discarded minimum. They tie on differing pairs. Which implementation gets approved can change even when the aggregate error count stays the same. The [explorer](index.html) shows both decisions.

## Blind adjudication had a serious limitation

A manual trace and a separate executable rule agreed on all 112 examples. They share an author. Before any solver ran, a fresh Qwen3.5 27B context computed the 48 reserved answers using only policy text and inputs. **It agreed on 9 of 48.** We retained every disagreement. The frozen protocol gives primary authority to executable rules. A direct model answer was unreliable for this task. Human expert sign-off is pending.

The predeclared agreement-only check leaves nine audit inputs across five workflows and 15 visible passers. Its apparent gain is 2.00 points. It removes the entire seating workflow and changes who counts as an audit passer. It cannot validate the primary result. After collection, a second set of deterministic calculations reproduced all 48 audit answers. The same author wrote that check with knowledge of the results. [Inspect every disagreement and the supporting calculations](AUDIT.md).

## The completion bottleneck

Both agents received two visible examples, a 900-token limit per turn and one chance to revise a failed first attempt using test feedback. No failed attempts were replaced.

| Local agent | Attempts | First pass | Repair turns | Final public passes |
| --- | ---: | ---: | ---: | ---: |
| Qwen3.5 9B, 4-bit | 24 | 1 | 23 | 4 |
| Qwen3.5 27B, 4-bit | 24 | 10 | 14 | 13 |

Of the 31 final public failures, 30 raised errors or returned an invalid shape and one completed with wrong values. Of 85 generations, 49 reached the token cap. The cap and completion errors co-occurred frequently. The experiment does not isolate a causal effect of token budget. No service-ticket submission qualified. A failed public attempt receives no audit label.

These are genuine model-generated submissions to newly written synthetic workflows, using a constrained Python test-and-revise loop. No production agent or customer workflow was evaluated. The tasks were held out from prior Foundry studies, with unknown overlap in model pretraining. They are now retired from blind evaluation.

## Verify the record

From the repository root, use Python 3.11 or later. These commands read recorded outputs without executing model code.

```sh
python3 studies/workflows/analyze.py
python3 studies/workflows/crosscheck.py
python3 studies/workflows/audit_check.py --check
```

The [methods](METHODS.md) cover fresh process replay on macOS, model and prompt provenance, raw evidence, and the distinction between regrading and sampling new submissions. The [results record](records/results.json) includes every strategy and sensitivity analysis.

**Next study.** Calibrate the token budget on separate development tasks. Freeze new workflows and a sampling plan with enough valid competing submissions to make disagreement measurable. Have independent reviewers derive and reconcile audit answers before seeing model outputs. Keep the fixed boundary comparator and report the extra execution cost.
