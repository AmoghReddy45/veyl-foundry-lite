# When does a small regression suite travel well?

**Changing the repository was an easy test of transfer. Changing the fault was much harder.** We learned the same three test cases from any nine repositories. In the tenth they always caught every seeded fault. The identical approach missed three quarters of the altered copies when we hid a whole kind of fault during selection.

This is an **exploratory calibration** designed after the [primary experiment](README.md). Every unaltered patch had passed. The six changes below were chosen after inspecting their shared implementation structure. They illustrate risks of test selection. They cannot measure how often an agent makes mistakes.

[Open the offline explorer after cloning](index.html#fault) · [Mutation records](calibration.json) · [Every fold](transfer.json) · [Fixed budget](fixed.json) · [Run it](METHODS.md)

## A failure in five seconds

In **Seeded faults**, choose **Nested edit spends a slot** and **click-1**. The [original patch](records/attempts/click-1.json) only stores a history entry at depth one. We changed `== 1` to `>= 1`. Now a successful inner edit records a separate undo even when the enclosing edit is cancelled.

Reserved case 215 cancels a group of edits, commits two more changes and tries three undos. Both real changes can be undone. The third call must return false. On the altered copy it returns true. Two redos then recover the wrong command. The group help reads `home` where the unaltered implementation returns `v16`.

Only six of 252 cases catch this change in that patch. When the training data contain no nesting faults, all 24 minimum suites miss all 30 examples of this defect. That statement is conditional on minimizing case count. A third test can help.

## The controlled changes

We applied one transformation at a time to each of 30 submitted patches. The [mutation code](mutation.py) checks that it only edits added lines, reconstructs the complete diff and compiles the result. The traversal guard occurs either once in a common helper or once per direction. We change both guards when duplicated. Every altered copy passes the visible example. Every original passes all 252 cases. Each cell below counts altered copies detected out of 30.

| Deliberate change | All six fresh probes | All six retained probes | Equal-value check | Extra package client | Full audit |
|---|---:|---:|---:|---:|---:|
| Catch only Exception during rollback | 30 | 30 | 0 | 30 | 30 |
| Record nested commits independently | 0 | 0 | 0 | 0 | 30 |
| Retain one extra history entry | 0 | 0 | 0 | 0 | 30 |
| Leave redo available after a new branch | 0 | 0 | 0 | 0 | 30 |
| Allow zero capacity | 0 | 0 | 0 | 0 | 30 |
| Permit traversal at edit depth one | 0 | 0 | 0 | 0 | 30 |

These are **six faults repeated on 30 patches**. Only seven different patterns of failing case numbers occurred. The changes exercise shared history logic. The equal-value test targets a different failure, replacing a handle with a new copy. Its own positive controls detect that substitution in every package.

## Does a compact suite generalize?

Construct a binary matrix with an altered copy per row and a reserved case per column. A one means that case caught the change. For each fold, find the fewest columns that hit every training row. Break ties by the earliest sequence of case numbers. Apply those columns to held-out rows. The rule and tie-break are exploratory. The 252 case definitions were frozen before the original agents ran.

- Hold out a **repository**. Train on 162 altered copies from the other nine projects. Test 18 copies in the tenth. Repeat ten times. Every fold selects cases 103, 215 and 223. All 144 tied minimum suites in each fold also detect all 18.
- Hold out a **fault**. Train on 150 altered copies representing five faults across all ten projects. Test all 30 copies with the sixth fault. Repeat six times. Agent implementations recur across this split. This measures extrapolation to a missing kind of failure on familiar implementations.

| Omitted fault | Selected cases, one-based | Caught / 30 | Uniform expectation | Tied suites | Range across ties | Mean across ties |
|---|---|---:|---:|---:|---:|---:|
| Branch | 55, 215, 223 | 0 | 6.00 | 1,728 | 0–30 | 2.50 |
| Busy | 1, 103, 243 | 0 | 9.52 | 1,216 | 0–30 | 3.55 |
| Capacity | 79, 215, 223 | 0 | 12.18 | 648 | 0–30 | 6.67 |
| Exception | 103, 215, 217 | 15 | 18.55 | 720 | 0–30 | 10.00 |
| Nested | 103, 223 | 0 | 1.41 | 24 | 0–0 | 0.00 |
| Zero | 103, 215, 223 | 30 | 11.15 | 144 | 30–30 | 30.00 |

At each fold's minimum size, first-in-order detects **30/180**, longest script first **45/180**, uniform sampling **58.82/180** in expectation, and the learned selector **45/180**. Averaging all optimal ties gives **52.72/180**. The extremes of 30 and 150 require choosing ties with knowledge of the test results. A different tie-break could reverse the comparison.

## Spend exactly three cases in every fold

We also compared simple rules requiring no training executions. This prevents the two-case nesting fold and repeated parameterizations of the longest script from determining the result.

| Selection rule | Held-out repository | Held-out fault |
|---|---:|---:|
| Uniform among triples covering all training rows | 180 / 180 | 53.00 / 180 |
| Uniform among all triples | 59.50 / 180 | 59.50 / 180 |
| Three longest distinct scripts | 60 / 180 | 60 / 180 |
| Greedy coverage of adjacent operations | 60 / 180 | 60 / 180 |

Each rule spends three expected answers and three executions per held-out copy, assuming answers do not carry over. Answers can be reused within a package. Script lengths vary and learning from the training matrix incurs substantial extra cost. Length counts symbols in the trace notation. The last rule adds the script covering the most new adjacent symbol pairs, including start and end markers, preferring shorter scripts in ties. Both deterministic rules resolve remaining ties by declaration order. The three-case nesting fold has 15,360 perfect training triples. Their mean held-out detection is 0.28125 of 30.

[transfer.py](transfer.py) solves exact set cover with binary masks and counts all tied subsets. If a row has m mismatches, the probability of missing it with k distinct cases drawn uniformly is C(252 − m, k) / C(252, k). Summing detection probabilities gives the exact expectation before rounding. [fixed_budget.py](fixed_budget.py) independently counts subsets by grouping columns and weighting their multiplicities. It also checks all minimum sizes, tie counts, ranges and means. [Tests](test_history.py) compare the solver with brute force on 240 small matrices.

**Decision.** Keep the full audit. A perfect score on transfers between repositories leaves the same fault families on both sides. A stronger validation plan also holds out mechanisms and varies implementations. These paired illustrations reuse the same data, and neither split warrants independent-trial error bars or a claim about production defects.
