# Did the refund inquiry come back?

A fictional support team solved a refund inquiry on January 18. A service
ledger confirmed the remedy ten minutes after arrival. The ticket closed on
January 21. A linked follow-up arrived on January 22, inside seven days.
The [hand-checked reference](reference.json) therefore has **one assigned
problem, one repeat and zero durable resolutions**. A solved status alone
would leave the remedy unverified.

## Replay the fixture

Use Python 3.12 or 3.13 from the repository root. Choose fresh output directories.

```sh
export PYTHONPATH=src
mkdir -p .work
python3 -S -m labs.deployment.importers.zendesk labs/deployment/importers/zendesk/example .work/zendesk
module=labs.deployment.shadow.private
python3 -S -m "$module" validate .work/zendesk
digest=$(python3 -S -m "$module" freeze .work/zendesk)
python3 -S -m "$module" evaluate .work/zendesk "$digest" .work/zendesk-report
python3 -S -m "$module" verify .work/zendesk "$digest" .work/zendesk-report
cat .work/zendesk-report/summary.json
python3 -m pytest -q labs/deployment/tests/test_zendesk.py
```

The importer writes the five [private shadow files](../../shadow/private/README.md),
`timeline.json` and `reconciliation.json`. Compare the printed evaluation and
verification receipts. They must agree. The study withholds a recommendation.
The sample is too small to support a forecast and the repeat differs from the
training week.

## Source and mapping

`winnilab-zendesk/1` is a **local Winnilab projection** of Zendesk Support API v2.
Only fictional files have been tested. No account, API credentials, network
access or write permission are needed. Obtain an authorized operator's local
snapshot containing only the approved tickets, linked follow-ups and their
complete per-ticket audit histories. The operator needs visibility into those
tickets and read access to their audits. Zendesk lists agents for the
[per-ticket audits endpoint](https://developer.zendesk.com/api-reference/ticketing/tickets/ticket_audits/#list-audits-for-a-ticket).
Keep acquisition outside this tool. No global audit export is needed.

Use the [source example](example/source.json) to assemble a single-workspace
snapshot. Supply positive integer IDs, UTC timestamps in `YYYY-MM-DDTHH:MM:SSZ`
and matching workspace aliases in all inputs. The importer converts instants
to the plan's fixed UTC offset. Arrival in the shadow assignment uses minute
precision. The timeline retains seconds. Split studies at offset changes.

| Input | Interpretation |
|---|---|
| [Tickets](https://developer.zendesk.com/api-reference/ticketing/tickets/tickets/) with `id`, `created_at`, `followup_ids` | Each root starts the original clock. The closed parent's list maps each child to its underlying problem. Use an empty array for no known children. |
| `pages[].audits[]` with `id`, `ticket_id`, `created_at`, nonempty `events` | Event identities combine audit and event IDs. Repeated pages count as excluded duplicates. Conflicting normalized identities reject the import. |
| [Audit events](https://developer.zendesk.com/documentation/ticketing/reference-guides/ticket-audit-events-reference/) with `id` and `type` | A Comment becomes an update. Create and Change require `field_name`. Status and group events need `value` and Change also needs `previous_value`. Other event types and fields are excluded. |
| `status` | Pending, solved and closed retain separate labels. A move from solved to an active category becomes reopened. Remaining categories become updates. Use built-in categories for custom statuses. |
| `group_id` | Use decimal strings or null. A first assignment is assigned. A change between distinct groups is a transfer. Select queues where this signifies escalation. |
| [Evidence](example/evidence.json) | Keep one preassigned workspace alias for each root, keyed privately by ticket ID as a string. Supply independently reviewed intake, staffing, labor, wait, touches, resolution, follow-up and review evidence. |

A child in two parents' lists, an unlinked ticket outside the approved roster
or a referenced child missing from the snapshot makes follow-up incomplete.
Do not guess links from messages or customer identity. Zendesk only exposes
follow-up IDs after closure. If snapshot completeness cannot be confirmed,
set `follow_up` to `missing`. Set `remedy_evidence` to `unknown` and
`resolution_minutes` to null without independent proof. Ticket events cannot
establish staff hours, customer outcomes, remedy authorization or review labels.

## Reconcile counts and protect inputs

Count each ticket row and each nested audit event once per occurrence.
A dangling child reference contributes one incomplete unit for the missing
ticket. The fixture has two tickets and six events. Seven units are accepted
and one notification is excluded. No units are incomplete. Replaying the first
page adds four excluded duplicates while preserving the timeline, case alias
and denominator. Review any gaps before interpreting results.

The importer reads only the four local input files. It has no service client
or production write operation. Keep private inputs outside the checkout and
strip names, messages, attachments, customer identifiers and credentials
beforehand. Tests inject those fields to check that neither successful output
nor failures disclose them. Exit 2 reports a version, data or file error.
Complete the [partner review](../../shadow/FIELD_REVIEW.md) before any field work.
