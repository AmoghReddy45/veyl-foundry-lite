# Paired audit tables

[Experiment](README.md) · [All scheduled sessions](records/attempts.csv) · [Eligible paired cases](records/paired.csv) · [Rebuild](METHODS.md)

## Exposure by repository

Three sessions per row. Passes require agreement on all 252 continuation cases. The primary effect is fresh minus retained wrong approvals per eligible submission, in percentage points. Positive values favor the retained reference.

| Repository | Watched component | Eligible | Multi-file | Upstream failures¹ | Passes | Fresh wrong | Retained wrong | Δ pp |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| click | Command parameters | 3 | 3 | 0 | 3 | 0.0 | 0.0 | +0.00 |
| markdown_it | Child metadata | 3 | 3 | 0 | 3 | 0.0 | 0.0 | +0.00 |
| networkx | Edge stops | 3 | 3 | 0 | 3 | 0.0 | 0.0 | +0.00 |
| pygments | Filter tags | 3 | 3 | 0 | 3 | 0.0 | 0.0 | +0.00 |
| requests | Response hooks | 3 | 3 | 0 | 3 | 0.0 | 0.0 | +0.00 |
| rich | Style spans | 3 | 3 | 0 | 3 | 0.0 | 0.0 | +0.00 |
| sqlparse | Identifier tokens | 3 | 3 | 0 | 3 | 0.0 | 0.0 | +0.00 |
| tinydb | Jobs table | 3 | 3 | 0 | 3 | 0.0 | 0.0 | +0.00 |
| tomlkit | TOML array | 3 | 3 | 0 | 3 | 0.0 | 0.0 | +0.00 |
| werkzeug | Form value list | 3 | 3 | 0 | 3 | 0.0 | 0.0 | +0.00 |

¹ Eligible submissions failing at least one previously passing upstream test. These failures enter only the combined sensitivity.

## Primary comparisons

Wrong counts audit failures approved in expectation. Kept counts audit passes approved in expectation. Each observer reads one projected value. A six-question rule can choose one answer after running six probes per submission. Reading both ways can reuse the six answers. Upstream tests have separate cost and are excluded from probe execution counts.

| Method | Answers | Executions | Wrong | Kept | Wrong / eligible² | Kept / eligible² | Accepted / failed | Rejected / passed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Visible only | 0 | 0 | 0.00 | 30.00 | 0.00% | 100.00% | — | 0.00% |
| Upstream only | 0 | 0 | 0.00 | 30.00 | 0.00% | 100.00% | — | 0.00% |
| Fresh lookup | 10 | 30 | 0.00 | 30.00 | 0.00% | 100.00% | — | 0.00% |
| Retained reference | 10 | 30 | 0.00 | 30.00 | 0.00% | 100.00% | — | 0.00% |
| Random · fresh | 10 | 30 | 0.00 | 30.00 | 0.00% | 100.00% | — | 0.00% |
| Random · retained | 10 | 30 | 0.00 | 30.00 | 0.00% | 100.00% | — | 0.00% |
| Disagreement · fresh | 10 | 180 | 0.00 | 30.00 | 0.00% | 100.00% | — | 0.00% |
| Disagreement · retained | 10 | 180 | 0.00 | 30.00 | 0.00% | 100.00% | — | 0.00% |
| All six · fresh | 60 | 180 | 0.00 | 30.00 | 0.00% | 100.00% | — | 0.00% |
| All six · retained | 60 | 180 | 0.00 | 30.00 | 0.00% | 100.00% | — | 0.00% |
| All twelve reads | 60 | 360 | 0.00 | 30.00 | 0.00% | 100.00% | — | 0.00% |

² Weight repositories equally. The final two columns pool submissions and condition on the audit verdict. A dash means the relevant denominator is zero.

## Prespecified analysis and sensitivities

Only the primary row can change the default. Unique collapses identical diffs within a task and recomputes adaptive choices. Combined requires upstream compatibility as well as continuation success. The exact sign test excludes ties. When all repositories tie, the analysis returns 1 by convention and the standalone CLI omits the uninformative test.

| Analysis | Repos | Eligible | Passes | Wins / losses / ties | Δ pp | Bootstrap 95% | Omit one | Sign p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| primary | 10 | 30 | 30 | 0 / 0 / 10 | +0.00 | +0.00 to +0.00 | +0.00 to +0.00 | 1 |
| unique | 10 | 30 | 30 | 0 / 0 / 10 | +0.00 | +0.00 to +0.00 | +0.00 to +0.00 | 1 |
| combined | 10 | 30 | 30 | 0 / 0 / 10 | +0.00 | +0.00 to +0.00 | +0.00 to +0.00 | 1 |

## Where did behavior diverge?

Each submission can contribute to multiple families, at most once per family. The three history limits and two constructor paths multiply six scripts into 36 cases per family.

| Family | Scripts | Cases per submission | Submissions with a mismatch |
| --- | ---: | ---: | ---: |
| savepoints | 6 | 36 | 0 |
| recover | 6 | 36 | 0 |
| branch | 6 | 36 | 0 |
| evict | 6 | 36 | 0 |
| nested | 6 | 36 | 0 |
| reuse | 6 | 36 | 0 |
| boundaries | 6 | 36 | 0 |

## Deliberately broken controls

Counts of cases that detected each fault among the six probes and the 252 reserved scripts with parameters. These controls exercise one fault at a time and do not estimate natural prevalence.

| Repository | No rollback · probes | No rollback · reserved | Broken undo · probes | Broken undo · reserved |
| --- | ---: | ---: | ---: | ---: |
| click | 3 | 66 | 1 | 90 |
| markdown_it | 3 | 66 | 1 | 90 |
| networkx | 3 | 72 | 1 | 90 |
| pygments | 3 | 66 | 1 | 90 |
| requests | 3 | 66 | 1 | 90 |
| rich | 3 | 72 | 1 | 90 |
| sqlparse | 3 | 72 | 1 | 90 |
| tinydb | 3 | 72 | 1 | 90 |
| tomlkit | 3 | 66 | 1 | 90 |
| werkzeug | 3 | 72 | 1 | 90 |

## Secondary check

The separate [equal-value diagnostic](SUPPLEMENT.md) produced 0 mismatches among 30 eligible submissions. The [raw observations](records/identity.json) are indexed by the same patch keys as the primary records. This check does not change the primary outcome.
