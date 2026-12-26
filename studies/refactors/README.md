# When two coding agents agree on a wrong edit

**Both JavaScript patches in the comparison made the same mistake.** They treated a plain variable inside a labeled block as shorthand for an object property. The grader that selected tests by disagreement skipped that question. One patch passed the grader and still failed nine reserved checks.

[Inspect the comparison offline](transfer.html) · [Exact inputs and returns](transfer/misses.json) · [Reproduce](METHODS.md) · [Original results](TABLES.md) · [Scheduled sessions](records/attempts.csv)

## What counts as a failure?

The [task](contracts.py) required renaming static JavaScript properties while leaving plain variables alone. For the first reserved example, rename `parcel` to `shifted`. The only correct edit is at characters 33 through 38, counting from zero.

```js
// Input
outer: { inner: { parcel } } obj.parcel;
// Required
outer: { inner: { parcel } } obj.shifted;
// Both comparison patches
outer: { inner: { shifted: parcel } } obj.shifted;
```

Tree-sitter identifies the first occurrence as a variable inside a statement and the last as a property. Both patches inserted an extra label. This violates the exact editing contract even if the extra label has no observable runtime effect. The tests were targeted. **The mistakes were in the submitted code.** We did not edit any patch or supply broken implementations.

[Session 2](records/attempts/pygments-2.json) also missed a quoted property following a function expression. [Session 3](records/attempts/pygments-3.json) handled that access correctly. Their different answers on Q3 caused disagreement to choose it over Q2, where both were wrong. Open [transfer.html](transfer.html) locally to compare the two probes and the reserved inputs side by side with the original diffs.

## Three stages, one fixed cohort

We wrote ten new, multi-file refactoring requests across ten public Python packages. Agents had to add a language-specific planner, expose a package API and preserve exact source locations and formatting. Examples include correlated SQL aliases, Python comprehension scope, YAML anchors and Markdown reference links. These are ten variations of one kind of task. Six packages had appeared in earlier panels. The new requests and private checks were withheld during generation. We cannot establish that the agent had never seen the public code or similar tasks.

| Stage | What informed the test design | Reserved observations | Patches with a mismatch |
|---|---|---:|---:|
| [Primary](PROTOCOL.md) | Contracts locked before generation | 780 | 0 / 30 |
| [Additional stress cases](CHALLENGE.md) | First ceiling, before reading individual diffs | 810 | 0 / 30 |
| [Targeted development](TRANSFER_PLAN.md) | One inspected patch per project | 180 | 2 / 10 |
| [Targeted comparison](transfer/paired.csv) | Other two patches per project | 360 | 3 / 20 |

All 30 signed-in Codex CLI sessions completed and qualified. Each started with a clean parent checkout, one example, medium effort and a 300-second limit. No retries, no discarded attempts. Nineteen patches changed two files, eight changed three and three changed four. They passed all 31,197 executions of previously passing upstream tests. Those tests also pass without the new feature. One project supplies 8,903 of the 10,399 passing tests per round.

The first two audits cannot rank detection. Both used disjoint probe and reserved sets. Every candidate passed every probe and reserved input. [The original viewer](index.html) keeps this result separate. The original one-answer default remains the longest example.

The final search used the already public patches and the same task requirements. We read one implementation per project and tried three direct examples on two of those ten. We then froze the new tests before applying them to the other 20 implementations. The development cases stay out of the comparison. New probes and reserved templates target related behavior. Transfer here means recurrence in different solutions to the same task, with no claim about new projects.

## What did the graders catch?

For every strategy below, **all 17 automated passes were retained**. A wrong approval means accepting a submission that failed at least one of 18 reserved inputs. Each row uses the same 20 submissions. Counts integrate ties and sampling without replacement.

| Rule | Expected wrong approvals out of 3 | Expected answers across 10 projects | Probe runs |
|---|---:|---:|---:|
| Visible example or selected upstream tests | 3 | 0 | 0 |
| Plan agrees with returned text | 3 | 0 | 120 |
| First probe | 3 | 10 | 20 |
| Longest probe | 3 | 10 | 20 |
| Random one | 2.167 | 10 | 20 |
| Maximum disagreement | 1 | 10 | 120 |
| Random two | 1.467 | 20 | 40 |
| Random three | 0.900 | 30 | 60 |
| Random four | 0.467 | 40 | 80 |
| Random five | 0.167 | 50 | 100 |
| One miss of the inspected solution | 0.500 | 60 | 80 |
| All six | 0 | 60 | 120 |

Probe runs count logical inputs. Upstream tests incur separate costs. Disagreement runs every probe and checks one answer, choosing uniformly among ties. The development rule checks the inspected solution on six probes per project and selects uniformly among misses, or all six if there are none. Actual annotation time was not measured. **A simple three-probe sample missed slightly fewer failures in expectation than disagreement** while using half as many runs and three times as many answers. The result depends on which resource is scarce.

| Comparison submission | Failed probes | Failed reserved inputs | Failed templates | Decision from disagreement |
|---|---|---:|---:|---|
| [pygments-2](records/attempts/pygments-2.json) | Q2, Q3 | 18 / 18 | 6 / 6 | Reject |
| [pygments-3](records/attempts/pygments-3.json) | Q2 | 9 / 18 | 3 / 6 | Accept |
| [sqlparse-2](records/attempts/sqlparse-2.json) | Q2, Q3 | 18 / 18 | 6 / 6 | Reject |

For example, `sqlparse-2` returned zero edits for `SELECT parcel.x FROM (a JOIN t parcel ON a.k=parcel.k) WHERE parcel.v > 1`. The relation alias is in the outer SELECT. All four occurrences must change. [The other patch](records/attempts/sqlparse-3.json) changed all four. The strengthened SQLite check asks the engine to resolve the new name. Comparing query plans alone would miss this no-op.

The comparison has 45 mismatching observations on three solutions. Repeated names give three variants of each template. The exact plan-and-text check, text alone and separate language checks agree on every reserved outcome. The same study author wrote the checks. [All 30 results](transfer/inventory.csv) include the ten development sessions and their 36 mismatches separately. [Deliberate one-edit omissions](SUPPLEMENT.md) calibrated the answer checks only. The [previous seeded study](../savepoints/TRANSFER.md) is separate.

## How strong is the evidence?

Against the longest probe, disagreement reduced wrong approvals by **10 percentage points across all 20 submissions**. It improved two projects, tied eight and lost none. The exact two-sided sign test gives **p = 0.50**. The paired 95% repository bootstrap interval runs from 0 to 25 points. Dropping any one project leaves 5.56 to 11.11 points. Two independent case relabelings can erase the difference. With [all human decisions pending](transfer/pending.csv), the reduction can range from 0 to 10 points.

Only two repositories contribute a difference. The targeted tests were motivated by related implementations after two ceilings. These estimates cannot establish a generally better grader or a natural failure rate. A stronger test would freeze these failure mechanisms and grader budgets before collecting new implementations on different workflows and repositories.

## Recompute without a model

From the repository root with Python 3.11–3.13, run

```sh
python3 -m pip install .
python3 studies/refactors/transfer_report.py
foundry-lite compare studies/refactors/transfer/paired.csv --baseline longest --candidate disagreement
```

[Full replay and test commands](METHODS.md) · [All policy counts](transfer/summary.json) · [Probe choices](transfer/choices.json) · [Comparison CSV](transfer/paired.csv) · [Unscored human decisions](transfer/pending.csv)

## Publication record

The [design](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/401e7eb349cd13454f135da9db9743380b0452b6) preceded all sessions. The [language supplement](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/25c09e7546bf4a20614fd5cb836c0b4201092ad7) was added during collection. The [first selection](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/8449bc2d853777d8089588d74919fa626c69651d) preceded reserved testing. The [original ceiling](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/5cc8667ee912cbcc98c69f376e4530e87992405e) preceded the [stress design](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/27ccecd8090b767bfe746bb97c3645753d870578) and [stress selection](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/8d4266e1ecef9d936a9d9d9322c8cd0e912eb3d6). We published the second ceiling with the [final exploratory design](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/17d232e59eade31394556e8fe25402c90321fc64) and then the [paired selection receipt](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/f3605e322d2a2e20b0a91bc9abf4c3b7306f78de). Git verifies order and file identity. It cannot establish private access or prove when a local test was first run. The tasks are retired. Human review remains pending.
