# Billing replay · does the checker grade the stated job?

From the repository root, run `python studies/billing/validate.py`. No network, agent or API keys are involved. Each candidate runs through the original checker and the new checker in a temporary workspace. The script compares its fresh decisions and exact numerical evidence against [results.json](results.json). Use `--write` only when intentionally updating the record.

| Candidate or seeded fault | Original | Revised | Evidence |
|---|---|---|---|
| Reference | Pass | Pass | All ten input cases |
| Sum lines in reverse | Pass | Pass | Same results |
| JSON with spaces | Reject | Pass | Same sorted keys and values |
| Apply a future plan | Pass | Reject | 236¢ expected, 136¢ observed |
| Overwrite a charge | Pass | Reject | 143¢ expected, 43¢ observed |
| Combine two dates | Pass | Reject | 136¢ expected, 143¢ observed |
| Wrong default plan | Pass | Reject | 14¢ expected, 7¢ observed |
| Cap duplicate count | Pass | Reject | Two expected, one recorded |
| Ignore corrections | Reject | Reject | 136¢ expected, 160¢ observed |
| Keep deleted usage | Reject | Reject | 136¢ expected, 226¢ observed |
| Bill on arrival | Reject | Reject | 136¢ expected, 100¢ observed |

## Two defects can give the same wrong answer

Move the plan change in [stream A, line 1](../../examples/pipeline-replay-public/fixtures/stream_public_a.ndjson#L1) to one second after the API calls. Those 100 calls now cost 2¢ each. The corrected storage still costs 36¢. A repair that ignores the start time and one that defaults to growth both produce 136¢. Give a fresh account seven calls with no plan. The first repair now charges 14¢. The second charges 7¢.

## Evidence and limits

- [Original checker](../../examples/pipeline-replay-public/public_tests/baseline.py) is preserved from revision `206e299`. It compares serialized files, reverses the file order and checks invoice consistency on the same input.
- [Revision 2](../../examples/pipeline-replay-public/CONTRACT.md) spells out serialization, pricing, conflict and deletion rules. [Cases](../../examples/pipeline-replay-public/public_tests/cases.py) specify complete expected outputs with hand-calculated changes to the original gold records. They never call the solver. Additional cases cover equal effective times, UTC normalization, conflicting duplicates, correction order, tombstones and empty input.
- Each case contributes three typed artifact comparisons and three byte-stability checks under simultaneous file and row reversal. These 60 checks are correlated. Their count is not a sample size.
- The [matrix](validate.py) checks that the predicted invoice subtotal or duplicate count fails on the intended case. A subprocess failure or a rejection elsewhere cannot satisfy that condition.
- These are deliberately selected development controls derived from one solution. The valid alternatives share its logic. There is no independent human certification, blinded holdout or natural agent failure estimate here.
