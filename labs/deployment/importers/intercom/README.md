# Replay a fictional Intercom conversation

The [example](example/source.json) uses Winnilab’s `winnilab-intercom/1`
local JSON projection. It exercises an operator-prepared export offline.
No Intercom workspace, API token, vendor sandbox or production call was used.
The example tests these fields and mapping choices only.

## Run the replay

From the checkout root on Python 3.12 or 3.13, use fresh output directories.

```sh
export PYTHONPATH=src
mkdir -p .work
input=labs/deployment/importers/intercom/example
output=.work/intercom
report=.work/intercom-report
python3 -S -m labs.deployment.importers.intercom "$input" "$output"
module=labs.deployment.shadow.private
python3 -S -m "$module" validate "$output"
token=$(python3 -S -m "$module" freeze "$output")
python3 -S -m "$module" evaluate "$output" "$token" "$report"
python3 -S -m "$module" verify "$output" "$token" "$report"
python3 -m pytest -q labs/deployment/tests/test_intercom.py
```

Compare the [expected timeline](expected/timeline.json),
[human outcome](expected/outcomes.json) and [source counts](expected/reconciliation.json).
At 08:01 the bot replies. At 08:02 the team takes over. A human responds at
08:03. A snooze pauses the conversation at 08:04 and ends at 08:10. The
independent service ledger records a remedy after 20 minutes. A linked
contact the next day makes this **one problem, one repeat, zero durable
resolutions out of one**. The replay withholds a recommendation. The bot
receives no credit for the human remedy.

The source has two conversation records, two coverage checks and eight part
occurrences. Eight events enter the timeline. Two complete coverage checks,
one internal note and one repeated part account for the four exclusions.
The duplicate is already included in exclusions. Zero units are incomplete.

## Prepare the local projection

Only an approved operator needs read access to the relevant conversations
and part metadata. The importer itself needs local input files and permission
to create the output directory. Keep credentials, customer identifiers,
attachment data, text and contact information out of the export. The parser
selects individual fields and never copies the original parts to the report.

The field names follow Intercom REST v2.14
[conversation retrieval](https://developers.intercom.com/docs/references/2.14/rest-api/api.intercom.io/conversations/retrieveconversation)
and [conversation part metadata](https://developers.intercom.com/docs/references/2.14/rest-api/api.intercom.io/models/conversation_part).
That retrieval can return only the latest 500 parts. A short or capped reply
alone cannot prove complete history. Check coverage independently. The local
page grouping and interpretation below are the operator’s export contract.
Use explicit single-transition labels. See also Intercom's
[part type descriptions](https://developers.intercom.com/docs/references/1.4/rest-api/conversations/conversation-part-model).

| Source fields in `source.json` | Interpretation |
|---|---|
| `format`, `workspace`, `conversations` | Version above, alias matching the plan and a list of conversations belonging to this one workspace. |
| Conversation `id`, `created_at`, `linked_to` | Opaque string key and UTC epoch seconds. Null parent opens a root problem. A same-problem follow-up needs its parent key and operator-confirmed `link_verified: true`. Unverified or unresolved links create gaps. |
| `pages[].conversation_parts[]` | Local chunks. Each part needs a string `id`, integer `created_at` and `part_type`. Reconcile by conversation and part ID. Conflicting normalized events with the same key stop import. |
| `history_complete`, `expected_parts` | Operator attestation and independent distinct part count. A mismatch or unconfirmed coverage marks the follow-up missing, even on a linked conversation. |
| `comment` | Combine `author.type` with operator-confirmed `turn_origin`. Bots may speak under team or admin identities. Only a verified human turn maps to `human`. A contact turn is `customer` for an update or `repeat` for a confirmed repeat. |
| `assignment` | A team or admin `assigned_to.type` with verified `handoff: true` maps to transfer. With false it records an assignment only. |
| `snoozed`, `unsnoozed`, `timer_unsnooze` | Pause and resume. Neither ends the service clock. |
| `close`, `open` | Closure and reopening. Use `open` for an actual return from closed. Record a snooze ending as a resume. Closure alone never establishes a remedy. |
| `note`, redacted or unsupported part | Exclude internal notes. Redacted, ambiguous and unsupported events, including compound transitions, make the evidence incomplete. |

Event times use the plan's fixed UTC offset. The fixture's 06:00 UTC arrival
becomes 08:00 at +02:00. The timeline retains seconds and the shadow model
uses arrival minutes. Preserve one stable mapping from the source key to an
approved problem alias across reimports.

Supply [staffing and remedy evidence](example/evidence.json) separately.
A conversation alone cannot establish the staffing roster by skill, paid work
minutes, independently verified service outcome, complete seven-day follow-up
or blind review. Use `remedy_evidence` of `unknown` with null resolution
minutes if the ledger is unavailable. Supply the approved training history and
plan from the [private export contract](../../shadow/private/README.md).
Keep the output private and restrict review labels and observed outcomes to
the appropriate custodians. A real study requires the
[field review](../../shadow/FIELD_REVIEW.md) before access.
