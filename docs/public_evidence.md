# Evidence guide

| Question | Evidence | Limit |
|---|---|---|
| Which tests miss real source migration bugs? | [Ten requests, 30 Codex patches](../studies/refactors/README.md) · [20 paired decisions](../studies/refactors/transfer/paired.csv) · [All discrepancies](../studies/refactors/transfer/misses.json) | Zero primary failures. Targeted tests after code inspection, two informative repositories, automated review only |
| Does a compact test suite generalize to another fault? | [Hold out repositories or fault types](../studies/savepoints/TRANSFER.md) | Exploratory changes to separate copies of real patches, six repeated fault mechanisms |
| Does a reference held across undo behave like a fresh lookup? | [Paired history trial](../studies/savepoints/README.md) · [Recompute on your own cases](paired.md) | Ten projects, one shared stateful interface, machine checks, human decisions pending |
| How often do tests miss failures on new feature requests? | [24 withheld workflows](../studies/prospective/README.md) · [Public protocol](../studies/prospective/PROTOCOL.md) · [Commit and replay checks](../studies/prospective/METHODS.md) | New requests on existing public code, selected regression modules, finite input grids, human review pending |
| Do visible and upstream tests agree on real multi-file repairs? | [Six repositories](../studies/repositories/README.md) · [Private helper test sensitivity](../studies/repositories/ATTRS.md) | Historical changes, modified test modules only, human review pending |
| Does a disagreement rule beat a fixed test? | [Eight-workflow pilot](../studies/workflows/README.md) | Synthetic tasks, repeated agent attempts |
| Can the checker catch incorrect bills and accept equivalent JSON? | [Billing replay](../studies/billing/README.md) | Constructed regression controls |
| Can one omitted classification pass the full upstream suite and break a reversal? | [Moov ACH reproduction](../studies/moov/README.md) | A fixed revision and deliberately seeded defects |
| What was measured in the other coding studies? | [Veyl research index](https://veyl.work/evidence) | Historical reports. Their submissions are outside this release. |

The original [Moov write-up](https://veyl.work/moov-ci-gap-study) describes the historical trials. This repository replays the saved source changes and executes independently written checks. No inference calls are needed. The public-repository studies were independent reconstructions. No customer deployment or endorsement is implied.

Treat the [Ramp CLI result](https://veyl.work/ramp-coding-agent-study) as a historical grader outcome. The behavioral interpretation of the six configuration rejections requires revalidation. Do not infer a fresh pass or failure for those attempts here. The [Brex Substation result](https://veyl.work/brex-bounded-delegation-study) covers three workflows with three repetitions per deployment and workflow.
