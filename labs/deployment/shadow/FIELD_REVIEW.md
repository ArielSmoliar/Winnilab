# Private support shadow review

**Unapproved template.** Copy into the partner’s controlled workspace. Keep
the completed record private and outside this repository. Never paste ticket
text, credentials, customer identities or raw logs into this form. Keep
[#76](https://github.com/ArielSmoliar/Winnilab/issues/76) open until a
partner reviews real observations. A rehearsal cannot establish consent.

**First meeting.** Ask the support lead, operator and independent reviewer
which ticket types in one queue should stay with people. Agree on the
criteria below before requesting an export. If approval or a control is
missing, leave the queue with staff and record the missing item privately.

## Before access

Keep access disabled until a named partner representative approves the scope,
data handling and stop procedure. Review the integration separately. Use
opaque references here and keep the mapping to signed records, named
people and contact details under partner control.

| Record before collecting data | Agreed value |
|---|---|
| Partner authorization reference, permitted purpose, approver, date and expiry | Pending |
| Operational owner, escalation backup and incident contact | Pending |
| Approved fields and storage, access, retention and deletion dates | Pending |
| Eligible ticket types, exclusions, duplicate problem rule and approved suggestions | Pending |
| Baseline and untouched evaluation dates, time zone, holdout sampling and minimum per segment | Pending |
| Staffing, service deadlines, follow-up window and late-contact reconciliation | Pending |
| Forecast error margins, minimum agreement, uncertainty method and missing evidence rules | Pending |
| Critical stops, revocation owner and rollback drill date | Pending |
| Frozen plan digest, code revision and private custody location | Pending |

## Check the plan before collecting records

From the checkout root, run a fictional permissions drill without any
partner files. It blocks one attempted write, observes zero service writes
and routes the next case to a human with no shadow reads.

```sh
export PYTHONPATH=src
python3 -S -m labs.deployment.shadow.field rehearse
```

The [sample](field/rehearsal.json) checks metadata as of January 2, 2027.
Its 2099 expiry keeps the shared test fixture reproducible. The example
dates, references, five cases per type and 50% agreement threshold have no
standing in a partner study. With the
[#139 importer](https://github.com/ArielSmoliar/Winnilab/issues/139)
present, append `--export-plan labs/deployment/shadow/private/examples/passing/plan.json`
to verify the two examples agree.

1. Copy the [blank record](field/template.json) outside the checkout.
   Replace each `null`. Use lowercase aliases starting with a letter and
   containing only letters, digits and hyphens (2–64 characters, 3–32 for
   the workspace). Record the full 40-character Git revision, an approval
   alias like `approval-123456` and UTC dates in `YYYY-MM-DD`. The expiry
   date is exclusive. Rehearse revocation after approval and before access.
   Verify that the reviewer is independent of the operating team and that
   a backup can stop the study. Check every reference against its original.
2. Agree on all fields in `plan` with the partner. Use the
   [calibration rules](../calibration/README.md) for the baseline. This
   first design uses one fixed-offset queue, all eligible problems,
   `normal` or `specialist-exception` segments, a seven-day follow-up and
   no unresolved export gaps. Use `sanitized-helpdesk` or
   `sanitized-warehouse` only for the corresponding approved source.
   Record extra repeat and service-miss margins in basis points (100 per
   percentage point). Specify the minimum 95% Wilson lower bound for
   suggestion agreement as a whole percent. Record how the reviewer will
   handle clustered customers and shifts, drift and missing observations.
3. Run the first check below using paths in the controlled workspace.
   Save its `digest`, timestamp, revision and signatures under independent
   custody. If `minimum_sample_can_meet_agreement` is false, even perfect
   agreement at the minimum would miss the threshold. Revisit sample size
   before freezing. A true value alone cannot establish adequate power.
4. Before export, compare the operator’s `plan.json` with the entire
   preregistered `plan` object using the second check. Recheck before
   unblinding. A mismatch, expiry or failed check (exit 2) stops the study.
   A match (exit 0) checks metadata only. It cannot authenticate approvals,
   verify time of custody, grant access or enable deployment.

```sh
python3 -S -m labs.deployment.shadow.field check "$RECORD"
python3 -S -m labs.deployment.shadow.field check "$RECORD" \
  --expect-digest "$REVIEW_DIGEST" --export-plan "$INPUT_DIR/plan.json"
```

Keep the held-out outcomes and labels sealed. With an approved private path,
record the separate #139 `freeze` digest for the plan, training cases,
assignments and proposed actions alongside the review digest **before**
revealing any outcomes. Verify aliases across both periods, exclude future
information and fit human service on training data alone. After unblinding,
retain the independent verification result, discrepancy log and review
record privately. A revised forecast needs a new untouched holdout.

## During the study

1. Mirror approved fields through a read-only identity. Deny outbound actions,
   messages, queue changes and payment operations independently of the agent.
   Require a negative permissions test in an isolated environment. Retain
   a reference to the verified audit and to a monitored human-only route.
2. Keep every production decision with staff. Hide suggestions from handlers.
   Record each suggestion before outcome disclosure. Have an independent
   reviewer judge the required action without seeing the suggestion. Reconcile
   all assignments, failed reads, missing decisions and unresolved follow-up.
3. Stop on a write attempt, prohibited recommendation, missed mandatory handoff
   or audit gap. Disable mirroring, revoke the observer, quarantine suggestions
   and confirm the next ticket reaches a staffed human queue. Reconcile the
   action logs with the service owner. Record elapsed time, remaining risk and
   escalation evidence. Require new authorization before restarting.

## Decision after follow-up

| Evidence for independent partner review | Finding or private reference |
|---|---|
| Review and export digests, custody timestamps and verification result | Pending |
| Eligible, assigned, observed and unknown counts by type, including missing follow-up | Pending |
| Predicted, observed, error, confidence interval and margin for durable resolution, repeat contacts, p95 wait, staff minutes and service misses per type | Pending |
| Drift, inadequate sample, missed tolerances and discrepancy log | Pending |
| Matched suggestions, disagreements, critical events and missing evidence | Pending |
| Service audit, outbound write count, verification of human ownership | Pending |
| Rollback evidence, actual operator, date and unresolved discrepancies | Pending |
| Decision and rationale by type, owner and next review date | Pending |
| Independent reviewer and partner sign-off references and dates | Pending |

Default to human handling. Record **stop** after a critical failure or
**revise** when evidence is incomplete, imprecise or outside agreed margins.
Only consider a **supervised pilot** for reviewed low-risk types meeting all
criteria. The decision does not permit a rollout. Obtain separate approval
for [a supervised comparison](https://github.com/ArielSmoliar/Winnilab/issues/77).
AI effects, savings and potential staffing reductions remain unmeasured.
Only share a partner-approved disposition and non-sensitive evidence
references on GitHub.
