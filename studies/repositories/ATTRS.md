# When nine failed tests mean one calling convention

All three independently submitted attrs patches agreed with the reference on the visible example and all six prespecified probes. Each failed the **same nine tests** in the upstream suite. The tests reached two private helpers by position. The task required a new parameter to propagate through both helpers but did not specify its private argument position.

[Agent 1](agents/attempts/attrs-1.json) · [Agent 2](agents/attempts/attrs-2.json) · [Agent 3](agents/attempts/attrs-3.json) · [Original failing node IDs](agents/audit.json) · [Exact upstream test changes](https://github.com/python-attrs/attrs/commit/6e3786c599279f24e91b0d57ef448f7a85d7a69f)

## Reproducing the discrepancy

In the accepted implementation, the last four arguments of `_transform_attrs` are `kw_only, force_kw_only, collect_by_mro, field_transformer`. Every submission preserves the old order and appends `force_kw_only=True` after `field_transformer`. The same design difference occurs in `_ClassBuilder`.

For example, the new upstream test for an empty class calls this helper with seven positional arguments.

```python
_transform_attrs(C, None, False, False, False, True, None)
```

| Parameter | Upstream binds | All three submissions bind |
| --- | --- | --- |
| `kw_only` | `False` | `False` |
| `force_kw_only` | `False` | `None` |
| `collect_by_mro` | `True` | `False` |
| `field_transformer` | `None` | `True` |

This changes the meaning of the call before the assertion runs. A test that supplies the intended arguments by name can separate a private signature convention from behavior.

## A test-only counterfactual

After seeing the failures, we derived parameter names from the accepted source. [attrs_diagnostic.py](attrs_diagnostic.py) inserts only `name=` at existing argument offsets for ten positional calls to those two private helpers. This preserves the values, test bodies, assertions and submitted production code. One test makes two calls. We ran the whole module again and required identical node IDs and skips. There were 267 executed tests and one skip for each run.

| Source | Original failures | Failures with named calls | Public grid mismatches out of 360 |
| --- | ---: | ---: | ---: |
| Unchanged parent | 14 | 14 | 274 |
| Accepted implementation | 0 | 0 | 0 |
| Submission 1 | 9 | 0 | 0 |
| Submission 2 | 9 | 0 | 0 |
| Submission 3 | 9 | 0 | 0 |

The second diagnostic exercises only public behavior. It crosses two decorator APIs, two choices each for base and child class defaults, three force settings, three inherited field declarations and five local field declarations. We compare both signatures, field names and keyword-only flags, positional matching, dictionary conversion and evolution. Each program runs in a fresh worker against the same public code. The [measurements](attrs_diagnostic.json) retain output hashes, mismatching input combinations, private signatures, changed call locations and failure lists. This Cartesian grid covers specific settings with slots disabled. It does not establish equivalence for arbitrary programs.

## What this changes

**The original score remains 15 of 18.** With only this test-calling convention changed, all 18 pass. We found no public mismatch in the 360 cases. The correct contract interpretation still needs independent review. Any claim that these three rejections identify defective user-facing behavior would overstate the evidence. If the task intended exact private argument ordering, that requirement should be stated explicitly.

All 108 prespecified probe outputs matched the reference across the 18 Codex submissions. With no split anywhere, even consulting all six answers per repository cannot reproduce these three audit rejections. The policy experiment therefore cannot distinguish the rules on this cohort. The new diagnostic was developed after the scores were known. It is excluded from the original question pool and from all primary decisions.

## The older tests also disagree

A separate [post-hoc baseline](parent_tests.json) runs the **parent version** of the same test modules. The agents could read those tests. This measures how much the pre-change checks can tell us about the requested change. The parent passes every non-skipped test. The accepted implementation fails at least one earlier test in four of six repositories.

| Parent test modules | Failures on accepted repair | Failures on three agent repairs |
| --- | ---: | --- |
| Click | 5 | 5, 5, 5 |
| Marshmallow | 9 | 9, 9, 9 |
| Jinja | 1 | 1, 0, 1 |
| Python-Markdown | 0 | 0, 0, 0 |
| Rich | 0 | 0, 0, 0 |
| attrs | 11 | 0, 0, 0 |

A strict requirement to pass the old modules would reject eight patches that pass the updated audit. It accepts all three attrs patches. Every old test failure on a submitted patch also occurs on the accepted change. The parent suite can still protect unaffected behavior, but these counts show why grading a requested change requires checking the reference against the same gate.

## Verify

From `studies/repositories`, the two scripts check the saved records with the standard library. To reproduce the experiments from source, set up the [pinned macOS environment](METHODS.md) and use the second pair of commands.

```sh
python3 attrs_diagnostic.py
python3 parent_tests.py

"$py" attrs_diagnostic.py --work "$work"
"$py" parent_tests.py --work "$work"
```
