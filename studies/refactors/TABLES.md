# Paired results

[Study](README.md) · [Protocol](PROTOCOL.md) · [Session inventory](records/attempts.csv) · [Approval probabilities](records/paired.csv) · [All mismatches](records/mismatches.csv)

## Original submissions

Each row covers three scheduled sessions. The last four outcome columns count eligible submissions with at least one deviation. The effect is the reduction in wrong approvals per eligible submission, in percentage points. Positive values favor disagreement. Each selected question in a tie has equal probability.

| Repository | Eligible | Chosen by disagreement | Exact failures | Text failures | Language deviations | Upstream failures | Effect |
|---|---:|---|---:|---:|---:|---:|---:|
| dotenv | 3 | all tied | 0 | 0 | 0 | 0 | +0.00 |
| jinja2 | 3 | all tied | 0 | 0 | 0 | 0 | +0.00 |
| jmespath | 3 | all tied | 0 | 0 | 0 | 0 | +0.00 |
| markdown_it | 3 | all tied | 0 | 0 | 0 | 0 | +0.00 |
| parso | 3 | all tied | 0 | 0 | 0 | 0 | +0.00 |
| pygments | 3 | all tied | 0 | 0 | 0 | 0 | +0.00 |
| sqlparse | 3 | all tied | 0 | 0 | 0 | 0 | +0.00 |
| tinycss2 | 3 | all tied | 0 | 0 | 0 | 0 | +0.00 |
| tomlkit | 3 | all tied | 0 | 0 | 0 | 0 | +0.00 |
| yaml | 3 | all tied | 0 | 0 | 0 | 0 | +0.00 |

## How much does a check buy?

Wrong counts approvals of audit failures. Kept counts approvals of audit passes. Miss rate conditions on failing submissions and loss rate on passing submissions. These four columns pool sessions. Weighted wrong and kept use all eligible submissions as denominators and average across repositories. Random and adaptive policies contribute expectations. Costs count additional expected answers and logical probe executions across the panel. Upstream regressions cost separate executions.

| Grader | Answers | Runs | Wrong | Kept | Miss rate | Loss rate | Weighted wrong | Weighted kept |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Visible example | 0 | 0 | 0 | 30 | — | 0.0% | 0.0% | 100.0% |
| Upstream tests | 0 | 0 | 0 | 30 | — | 0.0% | 0.0% | 100.0% |
| Plan consistency | 0 | 180 | 0 | 30 | — | 0.0% | 0.0% | 100.0% |
| First probe | 10 | 30 | 0 | 30 | — | 0.0% | 0.0% | 100.0% |
| Longest probe | 10 | 30 | 0 | 30 | — | 0.0% | 0.0% | 100.0% |
| Disagreement | 10 | 180 | 0 | 30 | — | 0.0% | 0.0% | 100.0% |
| Random · 1 | 10 | 30 | 0 | 30 | — | 0.0% | 0.0% | 100.0% |
| Random · 2 | 20 | 60 | 0 | 30 | — | 0.0% | 0.0% | 100.0% |
| Random · 3 | 30 | 90 | 0 | 30 | — | 0.0% | 0.0% | 100.0% |
| Random · 4 | 40 | 120 | 0 | 30 | — | 0.0% | 0.0% | 100.0% |
| Random · 5 | 50 | 150 | 0 | 30 | — | 0.0% | 0.0% | 100.0% |
| All six | 60 | 180 | 0 | 30 | — | 0.0% | 0.0% | 100.0% |

## Is the difference stable?

The effect is longest minus disagreement on wrong approvals. The kept change is disagreement minus longest on approved audit passes. Both use equally weighted repositories and percentage points. The two-sided sign test drops ties. The interval resamples whole repositories 20,000 times. Leave-one-out drops one repository at a time. Flips counts the fewest independent label reversals needed to erase the direction. A dash indicates an undefined statistic.

| Audit | Pass / total | Wins / losses / ties | Effect | Kept change | Sign p | Bootstrap 95% | Leave-one-out | Flips |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Primary | 30 / 30 | 0 / 0 / 10 | +0.00 | +0.00 | — | — | +0.00 to +0.00 | 0 |
| Unique patches | 30 / 30 | 0 / 0 / 10 | +0.00 | +0.00 | — | — | +0.00 to +0.00 | 0 |
| First variants | 30 / 30 | 0 / 0 / 10 | +0.00 | +0.00 | — | — | +0.00 to +0.00 | 0 |
| Text only | 30 / 30 | 0 / 0 / 10 | +0.00 | +0.00 | — | — | +0.00 to +0.00 | 0 |
| Also upstream | 30 / 30 | 0 / 0 / 10 | +0.00 | +0.00 | — | — | +0.00 to +0.00 | 0 |
| Language projection | 30 / 30 | 0 / 0 / 10 | +0.00 | +0.00 | — | — | +0.00 to +0.00 | 0 |

Only the primary row determines the one-answer default. The language projection was added during collection. It accepts some behavior the exact contract excludes. None of these labels incorporate human review.

## Alternate checks on the answer keys

Each repository contributes 32 source documents. Changed counts the expected texts that differ from input. Sensitive counts the documents where the language projection distinguishes those versions. The last three columns cover omitting each individual marked edit from otherwise correct outputs. A different projection or a raised exception detects the omission.

| Package | Changed | Sensitive | Different | Raised | Same |
|---|---:|---:|---:|---:|---:|
| dotenv | 30 | 30 | 70 | 0 | 0 |
| jinja2 | 30 | 30 | 56 | 0 | 0 |
| jmespath | 29 | 29 | 46 | 0 | 0 |
| markdown_it | 32 | 32 | 90 | 0 | 0 |
| parso | 32 | 32 | 98 | 0 | 0 |
| pygments | 32 | 32 | 58 | 0 | 0 |
| sqlparse | 32 | 0 | 0 | 90 | 1 |
| tinycss2 | 30 | 30 | 54 | 0 | 0 |
| tomlkit | 30 | 30 | 43 | 0 | 0 |
| yaml | 30 | 30 | 44 | 0 | 0 |
