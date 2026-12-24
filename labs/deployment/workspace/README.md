# Who can release a support study?

This offline rehearsal for [#146](https://github.com/ArielSmoliar/Winnilab/issues/146)
gives each fictional workspace one frozen revision and one set of role assignments.
The operator runs the study. A second person must inspect its evidence and approve
the aggregate before any viewer can see it.

From the checkout root, run the two-workspace drill and the tests with Python 3.12 or 3.13.

```sh
mkdir -p .work
python3 -S -m labs.deployment.workspace > .work/workspace-drill.json
python3 -S -m unittest labs.deployment.tests.test_workspace_access
```

The JSON contains the released aggregate and two synthetic audit snapshots.
In `lab-a` an operator's self-approval fails. A reviewer reads the report and
approves it, and the intended viewer redeems a link once. The same link fails
in `lab-b`. During that workspace's evaluation the administrator revokes the
operator. The run cannot commit a report. The administrator stops the study
and deletes the records. Repeating the drill gives identical JSON even though
sessions and links change.

## Permissions

Deny every action outside this table. The trusted harness gives each person
one role in a workspace and issues each a separate random session once.
The service looks up the actor from that session on every request. The store
checks current authority and workspace again before reading or committing,
following the [M24 service check](../../security/REVIEW.md).

| Principal | Allowed actions | Restrictions |
|---|---|---|
| Administrator | `revoke`, `stop`, `delete`, `audit` | Cannot read the private report, approve or release it. |
| Operator | `import`, `run`, `evidence`, `export`, `stop` | One import and one committed run. Export requires independent approval and an active viewer. |
| Independent reviewer | `evidence`, `review`, `audit`, `stop` | Read the private report first. Confirm zero writes, rollback and reconciliation. Cannot release a link. |
| Report viewer | `view` | Only the approved aggregate with a matching session and unused link. Links expire after 300 seconds. |

## Study and evidence boundary

`Study` takes a workspace slug, the frozen 64-character lowercase SHA-256
revision, an exclusive UTC expiry date, an alias-to-role mapping and two
trusted adapters. `provision()` is a harness-only step. Give each simulated
client only its own session and the `request(token, workspace, action, payload)`
interface. The [drill](./__main__.py) illustrates each call.

* `freeze(bundle_bytes)` must validate the private export and return
  `(workspace, revision, expires_at)`. The store requires an exact match and
  checks the imported bytes again at execution.
* `evaluate(bundle_bytes)` returns a pair of private report bytes and an
  aggregate containing exactly `assigned`, `unknown` and `status`. Status is
  `within-margins` or `withhold`. Unknown cases require `withhold`. An
  independent reviewer can release an aggregate explaining a withheld result.
* The drill uses stand-ins for the [#139 adapters](https://github.com/ArielSmoliar/Winnilab/issues/139).
  A trusted host must validate the plan, run the offline evaluation, verify the
  results, bind the correct files to the study and enforce disclosure limits.
  Review flags are simulated attestations. [Partner approval and independent
  service evidence](../shadow/FIELD_REVIEW.md) remain required for field work.

## Audit and recovery

Each event records a one-based `seq`, UTC Unix seconds in `timestamp`, canonical
`workspace` and `revision`, `purpose` fixed to `support-shadow`, `actor` (a
provisioned `actor-N`, `unknown` or `system`), `action`, `subject` (target alias
on successful revocation or export, otherwise null), `result` (`allow` or
`deny`) and `previous` (the preceding event digest, initially 64 zeroes).
The snapshot ends immediately before its own audit read. Unknown requests
get the action `unknown`. Payloads, invalid workspace strings, sessions, links
and exception details stay out of the log.

The store checks the chain against a separate in-memory count and head.
Evidence reads and releases also compare the study contents with their saved
digest and reconcile successful transitions and aliases against the log.
A missing, changed or truncated event blocks release. Containment and deletion
remain possible. For an exception, the reviewer and partner service owner
inspect the independently retained audit and determine the disposition.
Keep people in charge of the queue. Stop mirroring, revoke affected access and
quarantine the revision. Restore access only after fresh approval and identity
checks, in a new study with distinct operator and reviewer sessions. No role
override, restart or self-approval path exists here.

Revocation invalidates outstanding links. Stop blocks further study work.
Deletion and expiry drop the input, report, aggregate, approval, links and
associated digests. Expiry runs on access or via the trusted scheduler hook
`Study.expire()` for idle studies. Audit and access metadata remain for
authorized review until the harness discards the study.

This is an in-memory model for trusted Python and fictional records. It has no
identity provider, durable audit service, process isolation or production
connections. A running callback can finish computing after revocation, but its
result cannot commit. A deployment needs independent authentication, a trusted
clock and retention scheduler, isolated workers, a protected audit checkpoint
and verified storage and backup deletion. Never load partner data into this drill.
