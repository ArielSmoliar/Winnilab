# Review an incident privately

[Issue #33](https://github.com/ArielSmoliar/Winnilab/issues/33) requires a consented external incident. This tool checks whether the supplied files agree. It cannot establish permission, provenance, operator identity, CI execution or a production repair. Keep the original evidence and any private preview outside the repository. No result is sent anywhere.

## Rehearse with fictional data

Install [Evidence Lab](STUDIO.md#try-both-examples). From the repository root, use a fresh folder for this example. The two job references and effort values in [the example](examples/studio/review.example.json) are invented. Both repair exports below run locally.

```sh
umask 077
D=$(mktemp -d)
S=labs/evidence/examples/studio
cp "$S/trace.json" "$S/ledger.json" "$S/regression.json" "$D/"
cp "$S/review.example.json" "$D/review.local.json"
for run in baseline repair later; do
  branch=repair
  expected=0
  if test "$run" = baseline; then branch=baseline; expected=1; fi
  code=0
  winnilab-incident feedback "$D/regression.json" "$D/trace.json" "$D/ledger.json" \
    --branch "$branch" --out-dir "$D/$run" || code=$?
  test "$code" = "$expected" || break
done
python -m evidence_lab.operator_review "$D"
```

Expect `private preview` and `rehearsal`. The original service committed twice, the simulated repair once. Neither the second export nor a rerun of a CI job counts as external evidence. Known normalized example digests cannot enter the external path. Other invented records could pass structural checks, so a human review remains necessary.

## Before an external trial

1. Agree privately on permission from the data owner, operator and organizer. Specify scope, allowed transformations, reviewers, storage, deletion date and withdrawal process. No real incident may be processed without authorization. Keep terms outside this tool.
2. Have the operator record the original effects, order, receipts, earliest dispute and gaps independently before seeing a reconstruction. Reconcile local aliases privately. Review the [Studio format and limits](STUDIO.md) and [provider mappings](PROVIDERS.md). Use only approved, minimized files and an independent service ledger covering the full time window. Stop if evidence or authority is missing.
3. Create a fresh private folder. Supply `trace.json`, `ledger.json` and one [regression](STUDIO.md) exported as `regression.json`. Record the selected operation and checkpoint. Use identical `--operation`, `--after` and applicable `--provider` or `--m13` options for every export and review. The command qualifies only the supported duplicate with a late commit and a verified first-write-wins repair. Preserve disagreements, inconclusive cases and other failures privately.
4. On the first private CI revision run [feedback](FEEDBACK.md) for the baseline and repair into `baseline/` and `repair/`. Inspect the unchanged prefix and the fresh comparison. On a later revision rerun the same saved repair offline into `later/`. Store all three result directories privately. Disable network access during replay and avoid public artifacts. Review actual job history, ancestry, configuration and the saved regression with the operator. Do not reuse one job's files for the other.

## Record the review

Create a new `review.local.json` following the example's field names. Use `kind` of `external` only after confirming real origin and all permissions. Each term is a separate true or false confirmation. Record these private fields.

- `operator` contains the operator's independently mapped service effects in order, disputed event and chosen checkpoint. Include attempt, relative milliseconds, receipt alias, unit and value. The script compares these with the reconstructed baseline.
- `jobs` contains the initial and later revisions in chronological order. Record the full 40-character commit, distinct local job aliases such as `job-1`, and `evidence_sha256` from each corresponding repair result as `regression_sha256`. This digest covers the canonical regression. Check the mapping to real job IDs privately.
- `effort` records separate elapsed seconds for setup, diagnosis and verification through the first verified repair. Exclude follow-up waiting. Help seconds are a subset. Record incremental adapter and production lines only once.
- `limits` lists applicable gap categories from `timing`, `scope`, `authority`, `unlinked-records` and `other`. Use an empty list if none. Keep the detailed explanation, disputes, unresolved fields and review date separately. Never approve a finding affected by unresolved evidence.

Run `python -m evidence_lab.operator_review "$D"` with the appropriate options. Exit 2 stops the review. A valid private preview exits 0. An operator should check the exact proposed summary, including timings and rare combinations, for identification risk. Withhold publication unless explicitly approved. Keep the digest and all notes private.

After the operator confirms the effects, verifies the later job, reviews limitations and explicitly approves the exact summary, record each confirmation in a separate private approval object. Its only keys are `review_digest` from the preview and four booleans, `operator_confirmed`, `later_ci_inspected`, `limitations_reviewed` and `approved_exact_summary`. Run the same command with `--approval "$D/approval.local.json"`. Any change to the review record or verified regression requires fresh approval. The result records an attestation and stays local. Only the exact approved summary may be considered for separate publication. A single incident gives no estimate of overall performance.
