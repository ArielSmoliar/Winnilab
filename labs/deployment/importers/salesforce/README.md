# Salesforce Service Cloud case replay

This offline exercise uses an operator-prepared JSON projection of one
organization. The synthetic example has no customer or production records.
A live Salesforce export has not been tested.

## Prepare the source under operator control

The importer needs local file read access and a new output directory. It
has no Salesforce client or login. Use an approved operator with read access
limited to the eligible [Case fields](https://developer.salesforce.com/docs/platform/field-reference/references/field-reference/salesforce-field-reference-case.html),
[CaseHistory](https://developer.salesforce.com/docs/platform/object-reference/references/standard-objects/object-casehistory.html)
and any available [CaseMilestone](https://developer.salesforce.com/docs/platform/object-reference/references/standard-objects/object-casemilestone.html)
records. No customer contact, changes to cases, broader history permissions
or service credentials are required. Treat unavailable history as a gap.
Keep customer and operator identities, credentials, free text, attachments,
and the reidentification key outside the projection.

Case history respects field visibility on the parent. Salesforce can emit
two records when a reference changes, one with a display name and one with
an ID. Retain the ID transition with local aliases. Strip the name values
and keep a marker for the display row to reconcile counts.

## Reproduce the fictional study

Run from the checkout root with Python 3.12 or 3.13. Choose two fresh output
directories. The example contains holdout observations and the answer key,
so keep the entire exercise private in any partner-controlled rehearsal.
Confirm authorization and separate custody before field work using the
[review guide](../../shadow/FIELD_REVIEW.md).

```sh
export PYTHONPATH=src
mkdir -p .work
source_dir=labs/deployment/importers/salesforce/example
out=.work/salesforce
review=.work/salesforce-review
python3 -S -m labs.deployment.importers.salesforce "$source_dir" "$out"
module=labs.deployment.shadow.private
python3 -S -m "$module" validate "$out"
token=$(python3 -S -m "$module" freeze "$out")
python3 -S -m "$module" evaluate "$out" "$token" "$review"
python3 -S -m "$module" verify "$out" "$token" "$review"
cat "$out/reconciliation.json" "$review/summary.json"
python3 -m pytest -q labs/deployment/tests/test_salesforce.py
```

The two printed evaluation receipts should match. The
[hand-checked reference](reference.json) contains the expected normalized
assignment, outcome, timeline and reconciliation. Nine source rows produce
eight accepted events and one excluded display row. The specialist transfer
at 08:05 and acceptance at 08:09 leave the 08:00 arrival unchanged. A
milestone completes ten minutes after arrival. A separate ledger verifies
a remedy at minute 25, five minutes before closure. A confirmed child case
and reopening the next morning yield **one repeat and zero durable fixes
out of one problem**. The small study returns `withhold`.

## Source contract

Use the [example](example/source.json) as a template. Version
`winnilab-salesforce/1` identifies this JSON projection, independent of
the Salesforce API release. Map one authorized organization per workspace.
The operator supplies `organization`, `specialist_queues`, linkage judgments
and visibility markers. Use stable, case-sensitive ASCII aliases of 1–64
letters, digits, hyphens or underscores for IDs. Keep the original mapping
private. The adapter only uses aliases while constructing the timeline.

Each row in one of these three arrays counts as one source unit. ID aliases
must be unique per object type. Replayed IDs producing identical events
count as duplicates within exclusions. Conflicting normalized events for a
single ID stop import. Reordering alone preserves the result.

| Array and fields | Meaning in the replay |
|---|---|
| `cases` with `Id`, `CreatedDate`, `ParentId` | Null parent starts the original clock. Include `parent_organization` and boolean `same_problem` for any parent link. Only an independently confirmed link to the same organization can count as a repeat. An unresolved or foreign link marks follow-up incomplete. |
| `history` with `Id`, `CaseId`, `CreatedDate`, `Field`, `accessible` | Use a false visibility marker if values are inaccessible. Preserve such a row as incomplete. When a whole slice is unavailable, record the gap in the private plan. |
| Status `OldValue` and `NewValue` | The operator maps local values to New, Working, Waiting and Closed. Waiting means pending. Leaving Closed is a reopening. Other changes to open status are updates. Unknown statuses and a changed parent are gaps. |
| Owner changes | Accept Owner, OwnerId, ownerAssignment, ownerAccepted and ownerEscalated. For `DataType` EntityId supply the two owner aliases. Moving into the specialist set from outside it counts once as a transfer. Other changes are assignments. Text markers matched by case, timestamp and field are excluded. Missing ID companions are gaps. |
| `milestones` with `Id`, `CaseId`, `IsCompleted`, `CompletionDate` | Record completion at its actual instant. For an unfinished milestone supply null completion and `CreatedDate`. Exclude it from observed completions. A contradictory completion flag marks a gap. Use an empty array if no milestones apply. |

Use timestamps with seconds and an explicit UTC offset or Z. The example
milestone at 01:10 with offset −05:00 is 08:10 at the plan's +02:00.
The timeline preserves event times, while assignments use the arrival
minute. Include only periods compatible with the plan's fixed offset.
Unrelated fields and no-op transitions are excluded. A missing required
field or incompatible version returns exit 2 with a fixed diagnostic.

Use [evidence.json](example/evidence.json) to bind each root alias to one
approved case alias, staffing, service observations and independent review.
Transfer counts do not measure labor. Obtain staffed hours and skill mix
from the roster, touches and minutes from handling records, and proof of
remedy from the service ledger. Neither a closed status nor a milestone
establishes a remedy. For missing proof use `unknown` and null minutes.
Reopen events remain on the timeline even when the private study cannot
attribute them to a verified remedy. See the [private export contract](../../shadow/private/README.md)
for the training, review, follow-up and retention rules.
