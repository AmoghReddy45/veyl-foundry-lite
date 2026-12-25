# Independent human review is pending

No reviewer judgments are included. The [packet builder](review.py) creates a new local queue for each reviewer. Run from `studies/repositories` with a fresh destination outside the checkout.

```sh
python3 review.py "$(mktemp -d)/packets"
```

It includes every distinct visible-passing diff across both model cohorts and the exploratory repairs, including upstream passers. Duplicates are presented once. Each packet gives a random ID, the parent revision, task, public example, submitted patch and blank review fields. The `coordinator` folder maps the random IDs back to patch hashes and runs. Keep it separate. Only the `review` directory is intended for reviewers. No agent or policy labels, status, hidden test IDs, reference diff or audit outcomes are attached.

This public release makes the provenance discoverable. A future reviewer should have no prior exposure to the outcomes and work from an offline parent snapshot without Git history or the Foundry checkout. Model style can give clues. Describe this as masked review if those conditions are met. The queue alone does not establish blinding.

## Suggested procedure

1. Two independent reviewers assess the requested behavior at the pinned parent, using the same task and example. Each records **accept**, **reject** or **uncertain**. Identify the relevant requirement and the evidence. For a rejection, include a reproducible counterexample when possible. Record ambiguous requirements and reasonable alternative interpretations explicitly.
2. Reviewers consider changes to public behavior, compatibility, regressions and the requested edit scope. A preference for a particular implementation needs support from the task or an existing contract. If executing code, use a separate disposable environment appropriate for untrusted submissions.
3. Lock both judgments before showing the upstream results. Report the full decision table, agreement, uncertainty and disagreements by repository. Have a third reviewer resolve disputed calls with a rationale. Retain original decisions.
4. Compare the independent verdicts with the automated decisions. Preserve the frozen results if a test or task changes and publish the revised analysis separately. Repeated runs of one change are clustered, even when their diffs differ.
