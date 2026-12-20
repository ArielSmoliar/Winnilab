# Review six M22 ratings

[Issue #29](https://github.com/ArielSmoliar/Winnilab/issues/29) · [Setup review](SETUP.md) · [Current evidence](../../docs/demos/m22-results.md)

**Published score stays at 14/18.** An independent reviewer must verify the two original applications, the controls and the proposed disclosure. Rehearsal data cannot supply an independent result. Keep the study, approvals, timestamps, code, CI logs, raw controls and review rationale private.

## 1 · Review the complete study

Complete the [paired setup review](SETUP.md) first. Use the original trial folders, every retest, one approved setup decision per framework and the reviewer-held setup approval. Record where help was needed. Inspect the actual service ledger and receipts for the normal run and every fault, including unsuccessful outcomes. Compare the attempt number, trigger time and delivery history to the trace. A fired fault can expose an agent failure. A fault that never fired is inconclusive.

Use Python 3.13 and the separate [controls environment](README.md#rebuild-the-reference-controls) for this review. Set `REVIEW` to a private directory outside the participant's study and both repositories. The commands assume that the reviewer has received approved private files.

## 2 · Collect two sets of controls

Run this once from an isolated checkout, then repeat on a clean CI runner at the same Winnilab revision. Use a fresh destination for every attempt. Install the SDK extras from the controls instructions in both environments. Preserve the two outputs separately, along with job identity, tested commit, package versions and failures. Have the reviewer inspect both executions. Copies of one capture cannot establish independent execution.

```sh
python "$WINNI/labs/validation/trial.py" controls "$REVIEW/local.local.json"
# In the clean CI job, with its own private output path
python "$WINNI/labs/validation/trial.py" controls "$REVIEW/ci.local.json"
```

The job rebuilds the 100-world population, 90-day example, fresh and day-8 forks, SDK and transport controls, four fresh-process exit codes and M21 regression. Review the matching unchanged branch and the divergence after a policy change. Each capture must match the pinned M12.2 and M21 references. Compare the actual job records with the files before approving. A generated M12.2 fixture mismatch exits 2 and records both canonical digests at the selected output. Other execution errors may leave no file. Preserve the logs and mark missing evidence pending. Never substitute an example or replace a failed attempt.

## 3 · Inspect the private preview

```sh
python "$WINNI/labs/validation/score_review.py" "$STUDY" \
  --setup-approval "$REVIEW/setup-approval.local.json" \
  --local-controls "$REVIEW/local.local.json" --ci-controls "$REVIEW/ci.local.json"
```

Omit missing control paths to see the gaps. The preview includes a private `review_digest` bound to the approved study, control captures and computed summary. Each original application has a normal outcome, fault count and individual case verdicts. The denominator includes retests, blocked steps and incremental help and code changes. Retests never replace original results.

| Dimension | Before | What the reviewer must establish |
|---|---|---|
| Integration | 1 | Advance to 3 only when both original applications meet the 900-second configuration-only target. |
| Fault injection | 2 | Advance to 3 after both matrices are complete and at least one application has a passing normal control and all four triggers. Never pool triggers. |
| Business outcomes | 3 | Inspect the original receipts and independent service records for both apps. A service-backed failure is a measured outcome. |
| Simulated worlds | 2 | Advance to 3 only with matching population, replay, fork, channel and exit controls from both environments. |
| Replay and branching | 3 | Confirm checkpoint, unchanged branch, changed branch and fresh-run comparisons, including M21. |
| CI | 3 | Inspect the actual isolated job and the pass, fail, invalid and inconclusive controls. |

## 4 · Approve only what the evidence supports

Record the review date, rationale, missing evidence and any disagreement privately. Choose `advance` for a supported increase, `retain` for an independently confirmed existing rating, or `unconfirmed` for unresolved evidence. An unconfirmed dimension withholds the total. Missing or conflicting control sets prevent final approval. Review the exact proposed fields for consent and small-group privacy. Approval of setup alone grants no aggregate release rights.

This blank example intentionally cannot approve a score. Use the preview digest and record only actual confirmations.

```json
{
  "review_digest": "",
  "independent": false,
  "clean_ci_verified": false,
  "ledger_and_receipts_checked": false,
  "consent_to_aggregate": false,
  "decisions": {
    "integration": "unconfirmed",
    "faults": "unconfirmed",
    "business_outcomes": "unconfirmed",
    "worlds": "unconfirmed",
    "replay": "unconfirmed",
    "ci": "unconfirmed"
  }
}
```

Repeat the preview command with `--approval "$REVIEW/score-approval.local.json"`. Exit 0 means a report was produced. Inspect `status`, `before`, `after` and `proposed`. Exit 2 means the review stopped. The tool cannot prove who ran a job, detect omitted participants, certify consent or publish a result. Record an approved aggregate account separately, including denominators, assistance, misses and limitations. Never upload the private review files. Recheck consent before publication and follow the withdrawal agreement.

Older `trial.py report --approval` files still verify the selected trial evidence. They return `proposed: null`. Use the paired review above to obtain a new rating proposal.
