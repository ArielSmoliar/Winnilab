# Reconstruct support history for a private replay

Start with a fictional example. Each adapter reads a versioned local projection
prepared by an operator. Check the adapter's guide against the source fields
and their meaning in the relevant queue. The examples use the same aliases to
make each result easy to inspect. Run them separately and never pool the cases.

## Reproduce a study

From the repository root, set `vendor` to the installed adapter directory
(`zendesk`, `salesforce` or `intercom`). Use Python 3.12 or 3.13 and a fresh
directory for each import.

```sh
set -e
export PYTHONPATH=src
vendor=zendesk
input=labs/deployment/importers/$vendor/example
mkdir -p .work
study=$(mktemp -d .work/replay.XXXXXXXX)
python3 -S -m "labs.deployment.importers.$vendor" "$input" "$study/export"
module=labs.deployment.shadow.private
python3 -S -m "$module" validate "$study/export"
frozen=$(python3 -S -m "$module" freeze "$study/export")
receipt=$(python3 -S -m "$module" evaluate "$study/export" "$frozen" "$study/report")
test "$receipt" = "$(python3 -S -m "$module" verify "$study/export" "$frozen" "$study/report")"
cat "$study/export/reconciliation.json" "$study/report/summary.json"
```

Exit 2 rejects an import. Fix the source in private before retrying. Keep the
input unchanged. Discard partial outputs after a storage error. The CLI reports
only totals or a fixed diagnostic.

## Four inputs

| File | Required contents |
|---|---|
| `plan.json` | [Private shadow v1](../shadow/private/README.md) plan with approved fields, authorization reference, expiry, workspace, fixed offset, eligible types, timing and margins. |
| `training.json` | Sanitized training cases in the same contract, using a separate period. |
| `source.json` | One vendor projection for one workspace. The adapter supplies the mapping and count unit. |
| `evidence.json` | Workspace and one `cases` entry per independently enumerated root problem. |

Each evidence row binds `ticket` (local join key as a string) to a
preassigned `case_id` such as `c-000016`. Preserve this mapping between runs
and across windows to detect overlaps. Supply `segment` and `person_requested`
as known at arrival. Record `workers`, `touches`, `wait_minutes`, `staff_minutes`,
`resolution_minutes`, `remedy_evidence`, `follow_up` and the independent `review`
using the private shadow definitions. Without proof of remedy, use `unknown`
and null resolution minutes. Keep the staffing ledger, original evidence,
permissions and alias map separately under operator control.

## Follow one problem through the output

The importer writes the five private shadow files and two private audit files.
The assignment contains only the case alias, original arrival minute, segment
and request for a human. Observations and reviewer labels have separate files.
A closure, handoff, bot message or milestone never creates a remedy.

**Timeline v1.** Each entry in `timeline.json` has a problem alias, an ISO
timestamp with the plan's UTC offset and a fixed event kind. The order is
event time then the private event key for ties. Ties alone cannot establish
causality. The original arrival starts the clock. Include events through
seven days after the verified remedy or, if absent, the service deadline.
Resolve linked chains to one root. Preserve all in-window contact events,
but count a problem with one or more repeats once. Record every distinct
transfer. Keep a reopening in the timeline even when there is no verified
remedy to reopen in the shadow model.

**Reconciliation v1.** In `reconciliation.json`, source units equal accepted
timeline events plus excluded and incomplete units. Identical retried events
are a subset of exclusions, as are out-of-window events. Conflicting normalized
events with the same identity reject the import. Gaps on a known chain mark
that problem's follow-up missing. A cycle, orphan or unrostered problem makes
the entire batch uncertain. If a rostered root lacks a unique opening, stop
instead of inventing an arrival. The denominator always comes from the approved
roster. Check it separately against the original source.

## Operating limits

These adapters exercise retrospective file replay. The operator preparing
the files sees outcomes. A prospective study requires independent custody,
a recorded freeze before disclosure, and the [field review](../shadow/FIELD_REVIEW.md).
The evaluator verifies the five study files. Retain the two audit files and
repeat the import against the controlled source to verify the timeline too.

Keep any private data outside the repository. Use a trusted offline host,
read-only inputs, no service credentials and a restricted output directory.
The CLI blocks Python socket and process launches. Host isolation, source
completeness, authorization, retention and deletion remain the operator's
responsibility. Inputs require regular UTF-8 JSON files with unique keys up
to 1 MiB each. The shared reader accepts at most 50,000 event units, 5,000
root problems and 1 MiB per output file. Split studies at changes in UTC
offset. Never truncate a history to fit an import.
