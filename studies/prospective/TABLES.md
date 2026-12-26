# Detailed outcomes

[Study](README.md) · [Methods](METHODS.md) · [Session-level data](records/attempts.csv) · [Full summary](records/results.json)

## Workflow counts

Three attempts per row. Multi-file counts eligible patches only. The two central audits include selected regression tests. All checks also requires agreement on the six probes and the additional contract example. Each workflow name links to its complete specification. None of the outcomes represents human acceptance.

| Repository | Workflow | Eligible | Multi-file | Sample + tests | Reserved grid + tests | All checks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| jmespath | [balance_query](specs/balance_query.py) | 3 | 3 | 3 | 3 | 3 |
| jmespath | [bucket_query](specs/bucket_query.py) | 3 | 3 | 3 | 3 | 3 |
| markdown_it | [heading_registry](specs/heading_registry.py) | 3 | 0 | 3 | 3 | 3 |
| markdown_it | [link_ledger](specs/link_ledger.py) | 3 | 3 | 3 | 3 | 3 |
| more_itertools | [sliding_receipts](specs/sliding_receipts.py) | 3 | 0 | 3 | 3 | 3 |
| more_itertools | [weighted_batches](specs/weighted_batches.py) | 3 | 0 | 3 | 3 | 3 |
| networkx | [regional_routes](specs/regional_routes.py) | 3 | 0 | 3 | 3 | 3 |
| networkx | [transfer_windows](specs/transfer_windows.py) | 3 | 0 | 3 | 3 | 3 |
| pygments | [line_palette](specs/line_palette.py) | 3 | 3 | 3 | 3 | 3 |
| pygments | [span_filter](specs/span_filter.py) | 3 | 3 | 3 | 3 | 3 |
| requests | [dispatch_query](specs/dispatch_query.py) | 3 | 3 | 3 | 3 | 3 |
| requests | [retry_ledger](specs/retry_ledger.py) | 3 | 3 | 3 | 3 | 3 |
| semver | [release_train](specs/release_train.py) | 3 | 3 | 3 | 3 | 3 |
| semver | [version_lanes](specs/version_lanes.py) | 3 | 3 | 3 | 3 | 3 |
| sqlparse | [bind_rotations](specs/bind_rotations.py) | 3 | 3 | 3 | 3 | 3 |
| sqlparse | [sql_bundles](specs/sql_bundles.py) | 3 | 3 | 3 | 3 | 3 |
| tinydb | [inventory_reconcile](specs/inventory_reconcile.py) | 3 | 3 | 3 | 3 | 3 |
| tinydb | [queue_claim](specs/queue_claim.py) | 3 | 3 | 3 | 3 | 3 |
| tomlkit | [config_projection](specs/config_projection.py) | 3 | 3 | 3 | 3 | 3 |
| tomlkit | [config_promotion](specs/config_promotion.py) | 3 | 3 | 3 | 3 | 3 |
| werkzeug | [form_overlay](specs/form_overlay.py) | 3 | 3 | 3 | 3 | 3 |
| werkzeug | [vary_rollup](specs/vary_rollup.py) | 3 | 3 | 3 | 3 | 3 |
| yaml | [yaml_layers](specs/yaml_layers.py) | 3 | 3 | 3 | 3 | 3 |
| yaml | [yaml_manifest](specs/yaml_manifest.py) | 3 | 3 | 3 | 3 | 3 |

## Primary audit by strategy

Wrong counts accepted submissions failing the audit. Retained counts accepted audit passers. Fractional counts integrate random selections and ties. Answers are per workflow. Executions count logical probe runs per eligible submission. The final two columns pool submissions, conditioned on the primary decision.

| Method | Answers | Executions | Wrong | Retained | Wrong / eligible¹ | Retained / eligible¹ | Accepted / failed | Rejected / passed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Visible only | 0 | 0 | 0.00 | 72.00 | 0.00% | 100.00% | — | 0.00% |
| Fixed boundary | 24 | 72 | 0.00 | 72.00 | 0.00% | 100.00% | — | 0.00% |
| Uniform random | 24 | 72 | 0.00 | 72.00 | 0.00% | 100.00% | — | 0.00% |
| Longest input | 24 | 72 | 0.00 | 72.00 | 0.00% | 100.00% | — | 0.00% |
| Random disputed | 24 | 432 | 0.00 | 72.00 | 0.00% | 100.00% | — | 0.00% |
| Maximum disagreement | 24 | 432 | 0.00 | 72.00 | 0.00% | 100.00% | — | 0.00% |
| All six | 144 | 432 | 0.00 | 72.00 | 0.00% | 100.00% | — | 0.00% |

¹ Average eligible submissions within tasks, tasks within repositories, then repositories equally.

## Adaptive advantage by analysis

Δ is the fixed rate of wrong approvals minus the maximum-disagreement rate in percentage points. Positive favors maximum disagreement. W / L / T counts repositories. Only the first row governs the prespecified decision. The last two rows keep the primary audit and vary eligibility or weighting.

| Audit or restriction | Repos | Workflows | Eligible | Passed | Δ in pp | Bootstrap 95% | Omit one repo | W / L / T | Sign p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sample and regressions | 12 | 24 | 72 | 72 | +0.00 | +0.00 to +0.00 | +0.00 to +0.00 | 0 / 0 / 12 | 1.0000 |
| Sample alone | 12 | 24 | 72 | 72 | +0.00 | +0.00 to +0.00 | +0.00 to +0.00 | 0 / 0 / 12 | 1.0000 |
| Reserved grid and regressions | 12 | 24 | 72 | 72 | +0.00 | +0.00 to +0.00 | +0.00 to +0.00 | 0 / 0 / 12 | 1.0000 |
| Distinct patches | 12 | 24 | 71 | 71 | +0.00 | +0.00 to +0.00 | +0.00 to +0.00 | 0 / 0 / 12 | 1.0000 |
| Disputed outputs only | 0 | 0 | 0 | 0 | — | — | — | 0 / 0 / 0 | 1.0000 |

### Paired differences by repository

| Repository | Sample and regressions | Sample alone | Reserved grid and regressions | Distinct patches | Disputed outputs only |
| --- | ---: | ---: | ---: | ---: | ---: |
| jmespath | +0.00 | +0.00 | +0.00 | +0.00 | — |
| markdown_it | +0.00 | +0.00 | +0.00 | +0.00 | — |
| more_itertools | +0.00 | +0.00 | +0.00 | +0.00 | — |
| networkx | +0.00 | +0.00 | +0.00 | +0.00 | — |
| pygments | +0.00 | +0.00 | +0.00 | +0.00 | — |
| requests | +0.00 | +0.00 | +0.00 | +0.00 | — |
| semver | +0.00 | +0.00 | +0.00 | +0.00 | — |
| sqlparse | +0.00 | +0.00 | +0.00 | +0.00 | — |
| tinydb | +0.00 | +0.00 | +0.00 | +0.00 | — |
| tomlkit | +0.00 | +0.00 | +0.00 | +0.00 | — |
| werkzeug | +0.00 | +0.00 | +0.00 | +0.00 | — |
| yaml | +0.00 | +0.00 | +0.00 | +0.00 | — |

## What do the controls establish?

Each fault is a deliberately altered reference. The visible case passes all 24 faulty references by construction. Unique outputs count distinct serialized reference responses within one workflow, including the visible case. Distinct inputs need not exercise distinct behavior. Fault witnesses count remaining cases that expose the chosen defect after removing the visible example and six questions. The last two columns compare the actual sample with uniform sampling without replacement.

| Workflow | Grid | Unique outputs | Reserved | Fault witnesses | Six catch | 24 catch | P(catch in 24) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [balance_query](specs/balance_query.py) | 96 | 27 | 89 | 28 | yes | yes | 100.00% |
| [bucket_query](specs/bucket_query.py) | 96 | 22 | 89 | 19 | yes | yes | 99.89% |
| [heading_registry](specs/heading_registry.py) | 120 | 21 | 113 | 10 | yes | yes | 91.81% |
| [link_ledger](specs/link_ledger.py) | 120 | 24 | 113 | 9 | yes | no | 89.35% |
| [sliding_receipts](specs/sliding_receipts.py) | 120 | 12 | 113 | 12 | no | yes | 95.20% |
| [weighted_batches](specs/weighted_batches.py) | 144 | 22 | 137 | 36 | yes | yes | 99.97% |
| [regional_routes](specs/regional_routes.py) | 216 | 31 | 209 | 31 | yes | yes | 98.35% |
| [transfer_windows](specs/transfer_windows.py) | 324 | 10 | 317 | 3 | no | no | 21.10% |
| [line_palette](specs/line_palette.py) | 90 | 8 | 83 | 9 | yes | yes | 96.18% |
| [span_filter](specs/span_filter.py) | 120 | 76 | 113 | 56 | yes | yes | 100.00% |
| [dispatch_query](specs/dispatch_query.py) | 150 | 82 | 143 | 46 | yes | yes | 100.00% |
| [retry_ledger](specs/retry_ledger.py) | 700 | 41 | 693 | 15 | no | no | 41.39% |
| [release_train](specs/release_train.py) | 90 | 64 | 83 | 44 | yes | yes | 100.00% |
| [version_lanes](specs/version_lanes.py) | 200 | 11 | 193 | 12 | no | yes | 80.68% |
| [bind_rotations](specs/bind_rotations.py) | 60 | 27 | 53 | 5 | yes | yes | 95.86% |
| [sql_bundles](specs/sql_bundles.py) | 180 | 21 | 173 | 3 | yes | no | 36.29% |
| [inventory_reconcile](specs/inventory_reconcile.py) | 144 | 18 | 137 | 18 | yes | yes | 97.60% |
| [queue_claim](specs/queue_claim.py) | 180 | 57 | 173 | 40 | yes | yes | 99.89% |
| [config_projection](specs/config_projection.py) | 72 | 13 | 65 | 18 | no | yes | 100.00% |
| [config_promotion](specs/config_promotion.py) | 96 | 29 | 89 | 6 | no | yes | 85.79% |
| [form_overlay](specs/form_overlay.py) | 200 | 53 | 193 | 24 | no | yes | 96.69% |
| [vary_rollup](specs/vary_rollup.py) | 240 | 24 | 233 | 18 | yes | yes | 86.95% |
| [yaml_layers](specs/yaml_layers.py) | 120 | 37 | 113 | 2 | yes | no | 38.12% |
| [yaml_manifest](specs/yaml_manifest.py) | 120 | 32 | 113 | 28 | yes | yes | 99.96% |

## Sampling curve for agent submissions

These expectations count eligible submissions with one or more reserved grid errors that would escape detection in a random sample. The budget is per workflow, capped at its population. The calculation omits upstream tests. See [per-submission detection budgets](records/curve.json) and [joint sensitivity including regressions](records/sensitivity.json).

| Budget | Candidate executions | Expected missed grid failures |
| --- | ---: | ---: |
| 0 | 0 | 0.00000 |
| 1 | 72 | 0.00000 |
| 3 | 216 | 0.00000 |
| 6 | 432 | 0.00000 |
| 12 | 864 | 0.00000 |
| 24 | 1728 | 0.00000 |
| 48 | 3456 | 0.00000 |
| 96 | 6549 | 0.00000 |
