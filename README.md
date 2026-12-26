# Veyl Foundry Lite

Foundry tests the graders used to evaluate coding agents. You can inspect individual submissions, replay a failure and compare two testing strategies on the same cases.

**Two Codex patches agreed on the same wrong edit.** Both rewrote a plain JavaScript variable as if it were an object property. A grader that looks for disagreement skipped the example. One of the patches passed that grader and failed nine reserved checks.

[**Inspect the failure and the comparison**](studies/refactors/README.md) · [Open the interactive report after cloning](studies/refactors/transfer.html) · [Reproduce](studies/refactors/METHODS.md)

All 30 new multi-file submissions passed the original audit and a second stress test. We then read ten implementations to design targeted tests. Of the other 20, **three failed**. The longest probe caught none, disagreement caught two, and checking all six caught all three. Each retained all 17 passing submissions. The difference came from two repositories. Human adjudication is pending.

## What changes with seeded faults?

**Three tests caught all 180 seeded faults across held-out repositories.** When we held out entire kinds of faults instead, the smallest-suite rule caught just 45. We made those changes on separate copies of 30 real Codex patches. All 30 originals passed, so the experiment cannot rank the strategies on naturally occurring failures.

[**Inspect the controlled comparison**](studies/savepoints/TRANSFER.md) · [Read the 30-session follow-up](studies/savepoints/README.md) · [Explore offline after cloning](studies/savepoints/index.html#fault) · [Reproduce](studies/savepoints/METHODS.md)

Across the two earlier panels, Codex ran **102 sessions on 34 newly written requests across 14 public projects**. We committed the designs before collection and the probe decisions before the reserved audits. The tasks were withheld until collection ended. Exposure to public source code is possible. Human review remains pending.

## Compare two graders locally

Use Python 3.11–3.13. This comparison reads a CSV without running agent code or calling a model.

```sh
python3 -m pip install .
foundry-lite compare studies/refactors/transfer/paired.csv --baseline longest --candidate disagreement
```

The [comparison guide](docs/paired.md) shows how to use your own data, weight repositories equally and bound results while labels are pending.

## What did the first 72 submissions miss?

**A reference solution can reward the wrong behavior.** Three Codex patches passed every original test for a new Requests feature. A later check registered a hook on a copy. One patch also changed the original request. The reference made the same mistake under the broader reading of the contract. Using it as the answer key would have rejected the two patches that isolated the hook.

[**Read the 72-session experiment**](studies/prospective/README.md) · [Inspect the before and after results](studies/prospective/isolation.json) · [Compare seven testing strategies](studies/prospective/TABLES.md) · [Reproduce the run](studies/prospective/METHODS.md)

We withheld 24 new requests across 12 public repositories and committed to the design before collection. All 72 submissions passed the original audit. That ceiling prevents ranking the testing strategies. A separate exploratory audit found two submission mismatches and five reference mismatches. Human adjudication remains pending.

Open the [offline explorer](studies/prospective/index.html) locally and compare Sessions 1 and 2 under **Dispatch query rotations**. The final number shows how many hooks the original request acquired. The [replay guide](studies/prospective/METHODS.md) covers the frozen evidence, five reference corrections and two controlled changes to disposable copies.

## How much do historical upstream tests tell us?

**Can the tests tell a good repair from a bad one?** Seven agent patches passed all 114 reserved Rich tests but rejected a required keyword. In another repository, three patches failed nine tests each because of the order of arguments in two private helpers. Naming the arguments in the test calls cleared every failure without changing the patches.

[**Read the six-repository study**](studies/repositories/README.md) · [Inspect the attrs discrepancy](studies/repositories/ATTRS.md) · [Open the offline explorer after cloning](studies/repositories/index.html) · [Replay the evidence](studies/repositories/METHODS.md)

In 18 full-checkout Codex sessions, all 18 multi-file submissions passed the visible checks and 15 passed the updated upstream modules. In 48 separate paired local trials, increasing the response limit from 900 to 2,048 tokens left qualification at 12. Two additional repair turns raised it to 17, with eight passing the upstream audit under every budget. The studies use different tools and inputs. Human adjudication is pending.

## Which extra test should a reviewer pay for?

Two local coding agents submitted 48 solutions to eight new workflows. Seventeen passed the visible tests. Four of those failed a separate audit.

[**Read the paired study**](studies/workflows/README.md) · [Inspect all 48 submissions](studies/workflows/attempts.csv) · [Recompute the results](studies/workflows/METHODS.md)

The disagreement rule appeared to beat a fixed boundary test by 2.38 percentage points. The entire gain came from a single-candidate workflow where the rule fell back to random choice. We kept the fixed test. The [blind automated review](studies/workflows/AUDIT.md) also exposed substantial disagreement about expected answers. Human review is pending.

Open [the workflow explorer](studies/workflows/index.html) locally and switch **Workshop seating** from Q1 to Q5. Inspect the submission, the public feedback and the audit failure. This pilot uses model-generated code. The two controlled studies below use deliberately introduced defects.

## Can the graders catch known mistakes?

**Can a coding agent's patch pass CI and still break a payment reversal?** On a pinned revision of Moov ACH, omitting one transaction code from a refactor leaves all 71 upstream packages with tests green. A simulated $1 million reversal retains its full debit in the file. The validator recalculates zero and rejects it.

Foundry Lite lets you reproduce that failure, inspect the patches and test the graders themselves. The second study shows how a billing grader missed five wrong implementations and rejected a correct one over JSON spacing.

| Experiment | Baseline detected | Revised checks detected | Controls accepted by revised checks |
| --- | ---: | ---: | ---: |
| [Billing replay](studies/billing/README.md) | 3 of 8 faults | 8 of 8 | 3 of 3 |
| [Moov ACH](studies/moov/README.md) | 12 of 32 omissions | 32 of 32 | 4 of 4 |

These are deliberately constructed faults. The three archived agent refactors passed both Moov suites. The omission above was introduced separately. These counts measure coverage on the listed cases and cannot estimate how often an agent would make a mistake.

## Inspect the evidence

Open [studies/index.html](studies/index.html) locally after cloning. Select a candidate to see its numerical discrepancy, failed tests and recorded result. The viewer works offline. No account or API key is required.

From the repository root, use Python 3.12 to rerun both billing graders and check the recorded Moov decisions.

```sh
python3 studies/billing/validate.py
python3 studies/moov/verify.py
python3 studies/report.py --check
```

## Reproduce Moov from source

With Git and **Go 1.26.4**, run the unmodified revision, the saved refactor and the one-code omission. The first run fetches public source and modules. Use a new output directory for each run.

```sh
python3 studies/moov/reproduce.py --out out/moov
python3 studies/moov/verify.py --run out/moov
```

For the full 36-candidate matrix, add `--full` and use a fresh path. The [experiment protocol](studies/moov/README.md) covers offline execution, source pins, raw Go events and a package-count discrepancy with the historical study.

## Grade and regrade a billing repair

Use a local Python 3.11+ environment on macOS or Linux. Run trusted code only. The [local runner](docs/security_model.md) executes commands on your machine.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
foundry-lite run --task examples/pipeline-replay-public --expect-fail
foundry-lite run --task examples/pipeline-replay-public --use-public-solution
foundry-lite regrade --run out/latest
python -m unittest discover -v
```

The starter charges 290¢ where the contract requires 136¢. The reference passes 60 checks across ten scenarios. Regrading verifies file hashes, reruns the saved checks against the saved submission and compares every decision. The [quickstart](docs/quickstart.md) explains the CLI and the [billing contract](examples/pipeline-replay-public/CONTRACT.md) defines the expected behavior.

## Project scope

This is the public, local component of [Veyl](https://veyl.work). The [evidence guide](docs/public_evidence.md) distinguishes the experiments you can rerun here from historical reports. See the [product overview](docs/product_overview.md) for managed evaluation and the [export manifest](PUBLIC_EXPORT_MANIFEST.json) for repository provenance.
