# Can a passing undo still leave a broken editor?

A plugin keeps a reference to a list of stops on a NetworkX route. An edit adds a stop, deletes the route and recreates it under the same key. Undo restores what a fresh lookup sees. Can the plugin still edit the live route through its original list?

**All 30 Codex patches passed this kind of check.** That left no failures to rank eleven test strategies. We then investigated what the tests could detect by changing separate copies of the patches. A three-case suite caught every seeded fault when tested on held-out repositories. Learning on five fault types and testing on the sixth gave a different result.

[Explore offline after cloning](index.html) · [Controlled transfer experiment](TRANSFER.md) · [All paired results](TABLES.md) · [Reproduce](METHODS.md) · [Primary protocol](PROTOCOL.md)

## Two different questions

| Evidence | Result | Decision |
|---|---|---|
| **Prospective.** Does observing a retained reference reduce wrong approvals on real submissions? | 30 eligible, 30 passed all 252 continuations. All 11 strategies approved all 30. | Keep fresh lookup as the one-probe default. No estimate of sensitivity to real failures is possible. |
| **Exploratory.** Can a smaller suite learned from known faults replace the audit? | With exactly three cases, suites covering every training fault detected all 180 altered copies across held-out repositories. Across held-out fault families they averaged 53 of 180, compared with 59.5 for random selection. | Keep the full audit. Repeated examples of the same defects make repository transfer look easy. |

In the explorer, open **Seeded faults** and select **Nested edit spends a slot**. The third undo should return false. On the deliberately altered Click patch it brings back cancelled work. The original patch handles it correctly. [Follow the code, tie sensitivity and simple baselines](TRANSFER.md).

## What was genuinely new?

We wrote ten new requests on pinned public Python packages. None asks for an existing upstream repair. Each request and its visible example went to three fresh Codex CLI sessions. The requests share a bounded undo and redo interface with nested edits, exceptions, live references and two entry points. The implementation details vary by project, from restoring TinyDB table IDs and caches to preserving TOML comments and serializing an edited document.

We used ten previously studied codebases and withheld the new tasks from publication during collection. The public code could be familiar to the model. The agents saw their own request, example, checkout and dependencies. We cannot establish absence from training or independently attest to all model inputs. The released tasks are retired.

This follow-up investigates a failure mode from the [earlier 72 sessions on 24 withheld requests](../prospective/README.md). The earlier exploratory checks found two submission and five reference mismatches. We kept the studies separate. The new requests deliberately concentrate on one mechanism, so neither the 30 sessions nor the 7,560 continuations represent independent domains.

## How the result was fixed in advance

1. We [published a design commitment](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/8f6a14bfb3ee582c8d0735bf4d4f8690ca17a7ba) before the first session. The [revealed design](design.json) covers the requests, prompts, worker, tests, reference controls, selection policy, schedule and upstream test identities.
2. After 18 complete sessions we [added a secondary check](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/ebf52da5ae6768130c539bd6391d3e4cb38cedc1) for equal-valued replacements, before reviewing patches or scoring submissions. This separately reported check leaves the primary decision unchanged.
3. Once all 30 sessions finished, we evaluated the visible example and the short tests. A [public receipt](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/2c046d247aa5faeb273ccdb3cd28b44e6d7c1898) fixed the changes, eligibility, probe outputs and choices before the reserved audit.
4. After the primary ceiling, we [locked the completed manifest and ten exploratory clients](https://github.com/AmoghReddy45/veyl-foundry-lite/commit/6f9d01563fd4650561762ad1ce36541b653f7a11) before applying those clients to the submissions. We designed the [mutation study](TRANSFER.md) later, after inspecting the shared code patterns. Its outcomes play no part in primary grading.

[Verify the chronology](ledger.py) from a full Git checkout. The commits bind the evidence to a sequence. They do not independently certify blinding.

## The paired test

Edit one object in place, replace it, then undo. In one process inspect a newly looked-up object. In another inspect the handle retained before editing. The two tests use the same input and expected value. Each arm pays for 10 distinct expected answers and 30 logical executions. Disagreement selection examines 180 outputs per arm before choosing one question per repository. With no disagreement at all it always falls back to uniform choice.

The reserved audit takes this further. It applies 42 other scripts at three history limits through two entry points, then edits through the handle that should be live. The package's ordinary API reveals whether the edit worked. This criterion deliberately emphasizes stateful behavior and overlaps conceptually with the retained-reference check.

Two reference paths agreed on 60 short probes and 2,520 reserved cases. One replays just the surviving edits on an untouched package. The other processes every edit using explicit save and restore callbacks. They share fixtures and an author. Disabling rollback or undo caused detectable failures in every package. All 30 agents also matched the secondary identity check, and all ten substitutions of an equal-valued copy failed it. All 30 matched the additional [package clients](clients.py) across commit, undo, cancellation and redo.

The [primary effect](records/results.json) was **0 percentage points** in wrong approvals per eligible submission, averaged equally across repositories. Every repository tied. Exact-diff deduplication and requiring upstream success gave the same result. The zero-width bootstrap and sign-test convention of 1 reflect a lack of informative differences. They provide no evidence of equivalence. We retain the original one-test default under the [prespecified rule](PROTOCOL.md#inference-and-default).

## Execution record

| Measure | Observed |
|---|---:|
| Scheduled / completed / eligible / distinct | 30 / 30 / 30 / 30 |
| Changes to two / three implementation files | 27 / 3 |
| Previously passing selected upstream tests / preserved skips per parent panel | 2,055 / 2 |
| Passing upstream executions on submissions | 6,165 |
| Reserved continuations matched | 7,560 / 7,560 |
| Retries / timeouts / disallowed edits | 0 / 0 / 0 |
| Input tokens, including cached | 3,968,908 |
| Cached input / output tokens | 3,619,406 / 72,519 |
| Commands / summed session seconds | 173 / 1,907.792 |

[Each record](records/attempts.csv) includes an implementation diff key, duration and token usage. We used Codex CLI 0.180.0-alpha.5.1 at medium effort with the hosted default model revision unpinned. Three concurrent slots, 300 seconds per session, 43.042–96.325 seconds observed. Summed session times overlap. Two or three files often include a package export. File count alone says little about difficulty. The selected upstream modules already pass on the unchanged parents, which lack the new API.

## What reviewers can check

- [Rebuild every comparison](METHODS.md) from the observations without model calls. Replay the submitted code separately on a restricted macOS worker.
- Try the [portable comparison CLI](../../docs/paired.md) with [machine labels](records/paired.csv) or a [blank human-review file](records/unreviewed.csv). The second withholds estimates until every case has a label.
- **Human review is pending.** Thirty randomized packets were prepared privately. No reviewers were contacted. The published results expose the answers. A future coordinator should record prior exposure and keep the mapping private.
