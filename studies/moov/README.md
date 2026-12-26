# When green CI misses an ACH reversal error

A single omitted `LoanDebit` leaves every upstream package with tests passing. The reversal still contains the right debit. The broken classifier ignores it when validating the batch, so the file fails validation. This example uses a public test fixture. No money moved.

| Variant | Upstream packages passing | Focused checks passing | Reversal |
| --- | ---: | ---: | --- |
| Pinned upstream | 71/71 | 33/33 | Valid |
| [Trial 2 refactor](patches/trial-2.diff) | 71/71 | 33/33 | Valid |
| [Trial 2 with LoanDebit omitted](patches/loan-debit.diff) | 71/71 | 30/33 | Calculated 0¢ against a 100,000,000¢ control |

## Reproduce

Run from the Foundry Lite repository root. Use Python 3.12, Git and Go **1.26.4** on a POSIX system with loopback sockets available. The Python scripts use only the standard library. The Go tests run on the host. Review the [execution boundary](../../docs/security_model.md) before running them.

```sh
# Read the recorded 36 decisions, with no Go installation or network
python3 studies/moov/verify.py

# Fetch the pinned source and modules, then run the three rows above
python3 studies/moov/reproduce.py --out out/moov
python3 studies/moov/verify.py --run out/moov

# Run all four controls and every omission, then check raw events
python3 studies/moov/reproduce.py --full --out out/moov-full
python3 studies/moov/verify.py --run out/moov-full
```

Each invocation needs a new output path. The full run invokes the upstream suite 36 times and can take several minutes. To reuse a checkout and a populated Go module cache, run the following after downloading dependencies once.

```sh
python3 studies/moov/reproduce.py --full --offline --repo /path/to/ach --out out/moov-local
python3 studies/moov/verify.py --run out/moov-local
```

The [runner](reproduce.py) exports the pinned commit from Git into a temporary directory and ignores working-tree edits. It checks the tree ID, verifies Go modules, checks that `go.mod` and `go.sum` are unchanged and disables further module downloads. The offline option skips both initial downloads. The recorded run used Go 1.26.4 on macOS arm64.

- **Source** [moov-io/ach at cc95789cb2cbe478ad48010c496f66805eab574c](https://github.com/moov-io/ach/tree/cc95789cb2cbe478ad48010c496f66805eab574c), Git tree `f418eb86d2b268c5a2b778188adbdb1fd2b9db84`.
- **Controls** The unmodified source and three saved agent refactors. [Trial 1](patches/trial-1.diff) changes only the domestic implementation. [Trial 2](patches/trial-2.diff) and [trial 3](patches/trial-3.diff) share logic across domestic and international batches. Each diff applies to upstream individually.
- **Mutations** [historical.csv](historical.csv) lists the 32 original targets, verdicts and package counts. The script deletes one named constant and its delimiter in a fresh copy. Sixteen edits target the shared classifier in trial 2. Sixteen target the unmodified [international batch switch](https://github.com/moov-io/ach/blob/cc95789cb2cbe478ad48010c496f66805eab574c/iatBatch.go#L430). Each site covers checking, savings, general ledger and loan codes across credit, debit and their return or notification-of-change variants. The regenerated LoanDebit source must match the saved diff byte for byte.

## How each decision is made

1. Run `go test -mod=readonly -count=1 -p=32 -json ./...` **before** adding any Foundry tests. Of 80 packages, 71 contain tests and nine have no test files. A surviving omission means the command succeeded. Individual upstream tests can skip. Missing packages, build failures and unclassified package exits abort the run. Some examples terminate on a balance error, so the runner records the specific fatal diagnostic when no test verdict is emitted.
2. Copy [invariants_test.go](invariants_test.go) into the root package and run `go test -mod=readonly -count=1 -p=32 -json -run '^TestFoundry' .`. The 32 totals checks use fixed numeric codes and independently specified amounts. For each code they require the public `ValidateTotals` method to accept the correct 173¢ control and reject one with the debit and credit swapped. These synthetic cases isolate totals classification. They do not certify that every code can appear in a complete valid file.
3. The 33rd check reads the [loan-credit fixture](https://github.com/moov-io/ach/blob/cc95789cb2cbe478ad48010c496f66805eab574c/test/testdata/loan-credit.ach) and reverses it at a fixed UTC time. It checks the original code 52, reversed code 55, amount, debit and credit controls, and final file validation. Omitting `LoanCredit` from the shared classifier prevents reading the input. Omitting `LoanDebit` fails only after the reversal has been built.
4. Check the exact set of failing probes and balance diagnostics. The shared omissions must fail both paths. The international omissions must fail only the international path. All four controls must pass both suites. Any disagreement causes a nonzero exit.

## Results and audit trail

| Omission site | Upstream caught | Upstream missed | Focused checks caught |
| --- | ---: | ---: | ---: |
| Shared classifier in trial 2 | 9/16 | 7/16 | 16/16 |
| International switch in upstream | 3/16 | 13/16 | 16/16 |
| Combined | 12/32 | 20/32 | 32/32 |

All 32 upstream detection decisions agreed with the historical record. **One package count differed.** For `shared-CheckingCredit`, 62 packages passed historically and 61 passed in this run. Both runs detected the omission. The cause of the difference is unresolved. The verifier prints package-count differences separately and retains the new test details.

[results.json](results.json) contains the measured package roster, source digests for both affected files, failed tests, fatal package diagnostics and focused observations for every candidate. Each fresh run also saves `upstream.jsonl`, `focused.jsonl`, their stderr streams and `result.json` under each candidate name. [verify.py](verify.py) without arguments checks record consistency. With `--run` it parses the fresh Go events again, compares them with the saved summaries and checks source digests against the committed run. Raw streams include host-specific paths and timings and stay local.

## What this establishes

The [historical study](https://veyl.work/moov-ci-gap-study) produced three agent refactors. This experiment replays their saved patches and reconstructs the omission matrix. It makes no model calls and does not regenerate the agent sessions. The 32 omissions are intentional, closely related changes. The focused checks were designed with those cases in view. The counts measure sensitivity to these edits at this revision. They cannot predict production failure rates, rank coding agents or establish the correctness of all ACH behavior.

This independent study uses modified source from Moov ACH. The patches show the changes to the original files. See the upstream [license](LICENSE) and [notice](NOTICE). No Moov sponsorship or endorsement is implied.
