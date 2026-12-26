# Compare two testing strategies

`foundry-lite compare` reads one CSV. It does not run submissions, contact a model or modify evidence. Start from the repository root with Foundry Lite installed, or substitute `python3 -m foundry_lite` for `foundry-lite` after installing the package dependencies.

```sh
foundry-lite compare studies/savepoints/records/paired.csv --baseline fresh --candidate retained
foundry-lite compare studies/savepoints/records/unreviewed.csv --baseline fresh --candidate retained --json
```

The [first file](../studies/savepoints/records/paired.csv) scores testing strategies against an automated behavioral audit. The [second](../studies/savepoints/records/unreviewed.csv) holds the same approvals and leaves every human decision pending. Keep them separate. Neither file establishes a human judgment.

## Bring your own panel

Use UTF-8, a header and one row per eligible submission. Here is a small illustrative file.

```csv
case,repository,workflow,audit,smoke,retained,uniform
one,A,edit,fail,1,0,1/3
two,A,edit,pass,1,1,1
three,B,restore,pending,0,1,0.5
```

The first four column names and order are fixed. Cases must have globally unique IDs. A workflow belongs to the repository on that row. Audit values are `pass`, `fail` and `pending`. Every other header names a strategy and each cell specifies its **probability of approval**. Use 0 for reject, 1 for accept, or a value such as `1/3` when one of three uniformly selected tests approves. Values are parsed as exact nonnegative fractions between zero and one. A blank, duplicate, missing or malformed value stops the comparison.

Both strategies must evaluate the same cases. The CLI cannot detect cases omitted entirely from a CSV or validate how the audit was chosen. Freeze a separate attempt inventory, report yield including ineligible attempts, and use checks disjoint from the audit. Use matched budgets when making a cost claim.

## Interpret the numbers

- **Wrong approvals** count expected approvals among audit failures. **Retained passes** count expected approvals among audit passes. The displayed counts pool labeled cases.
- **Reduction in wrong approvals** compares baseline minus candidate on audit failures with *all eligible submissions* as denominator. Average within each workflow, then across workflows in each repository, then across repositories. Positive favors the candidate. Change in retained passes uses candidate minus baseline with the same denominators. Check both before adopting a strategy.
- With complete labels, uncertainty uses whole repositories. The exact two-sided sign test drops tied repositories. With no nonzero differences it is omitted. A paired percentile interval uses 20,000 draws with seed 4119 and is omitted on fewer than two repositories or all ties. JSON also includes each repository effect and a leave-one-out range. These calculations require representative independent clusters for population interpretation.
- With pending labels, the point estimate and tests are withheld. The reported range covers all possible pass/fail completions. Each pending row contributes either zero or its weighted difference in approval probabilities. Sum the negative possibilities for the lower bound and the positive possibilities for the upper bound. This range is *not* a confidence interval. In the example above, the reduction can range from −25 to +25 percentage points.
- With complete labels, the CLI also reports how many individual relabelings could erase the observed direction. Sort the exact weighted contributions of possible flips that reduce the absolute effect toward zero, largest first, and stop once the sign changes or the effect reaches zero. This is a sensitivity analysis. It treats cases as independently relabelable, even when submissions are correlated. It does not infer an error rate or imply any particular label is mistaken.

A study with no audit failures cannot rank defect detection. A study with no audit passes cannot rank retention. See the [paired protocol](../studies/savepoints/PROTOCOL.md) for one application and [the tests](../tests/test_paired.py) for hand-calculated examples.
