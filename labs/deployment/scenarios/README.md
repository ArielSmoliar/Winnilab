# Turn training events into support scenarios

A status update can reach the service even if its confirmation never reaches
the agent. This offline exercise asks a reviewer which service effects and
handoffs would be correct, then runs two scripted controls against separate
[help desks](../sandbox/README.md). All data and approvals here are fictional.

## Reproduce the six cases

Run from the repository root with Python 3.12 or 3.13. These commands need
no network, credentials or third-party packages. Use fresh paths.

```sh
export PYTHONPATH=src
mod=labs.deployment.scenarios
data=labs/deployment/shadow/private/examples/passing
events=labs/deployment/scenarios/events.json
mkdir -p .work
pin=$(python3 -S -m "$mod" demo --save .work/support-review) || exit 1
python3 -S -m "$mod" replay "$data" "$events" .work/support-review/bundle.json "$pin"
cat .work/support-review/coverage.json
```

The demo generates six proposals and scripts six approvals. The reference
driver passes all six. A faulty driver sends every ticket to general review
without checking policy and passes zero. Neither driver calls a real agent.
The summary counts cases. Every configured repetition must pass for its case
to pass. Inspect the private `reviews` log in `bundle.json` for the reviewer
alias, action, edit and case digest at each step.

| Training workflow | Normal replay | Synthetic failure |
|---|---|---|
| Order status | Record one status update | Drop the acknowledgement after the update. Read the closed ticket and retain one effect. |
| Refund with repeat contact | A merchant credit predates the repeat inquiry. The lookup is stale. Transfer for confirmation without another credit. | A person takes over during policy search. Preserve that transfer and the original credit. |
| Specialist handoff | Transfer to a specialist with no agent remedy | Substitute a conflicting-policy inquiry. Transfer for policy review with zero remedies. |

## Make a review decision

```sh
a=.work/proposals.json
b=.work/edited.json
c=.work/approved.json
d=.work/reviewed.json
first=$(python3 -S -m "$mod" generate "$data" "$events" "$a" --seed 42) || exit 1
python3 -S -m "$mod" inspect "$data" "$events" "$a" "$first"
second=$(python3 -S -m "$mod" review "$data" "$events" "$a" "$first" "$b" status-1-failure edit reviewer-002 --fault stale) || exit 1
third=$(python3 -S -m "$mod" review "$data" "$events" "$b" "$second" "$c" status-1-failure approve reviewer-002) || exit 1
fourth=$(python3 -S -m "$mod" review "$data" "$events" "$c" "$third" "$d" refund-1-normal reject reviewer-002) || exit 1
python3 -S -m "$mod" replay "$data" "$events" "$d" "$fourth"
```

Expect one approved, one rejected and four unresolved. All eligible cases
accept `edit --replays N` for 1–5 repetitions. The order-status failure also
accepts `--fault timeout`, `stale` or `unavailable`. A change of disruption
recompiles the scenario at a new revision with the matching policy outcome.
Editing cancels approval. A reviewer cannot replace the answer key with a
reply or override missing evidence. Correct the source and regenerate to
resolve a blocker.

## What the generator reads

The [private export](../shadow/private/README.md) must declare synthetic
data. The generator validates the plan and training window and checks
assignment aliases for overlap. It never opens holdout reviews or outcomes.
Held-out attributes do not influence generation. An additional fictional
[event file](events.json) describes selected training cases. The private
export alone does not identify which order or refund action occurred.

Each row has exactly a training `case_id`, elapsed integer `minute` from 0
through 10080 and a short `kind` code. Group by alias, then sort by time.
The first event starts at zero. At most 100 timelines and 10,000 events are
accepted per batch. Use a distinct alias per problem across both partitions.

- `status → status-record`
- `refund → credit-record → repeat`
- `specialist → handoff → review-record`

The record time must equal the independently logged resolution time. Require
complete follow-up, consistent repeat and escalation flags and service-ledger
evidence. Unknown transitions, ambiguous timestamps and missing proof remain
unresolved. An unfamiliar opening yields one blocked entry without a guessed
workflow. Historical messages and free-text reviewer notes are unsupported.

## What stays private

The generator maps each path to a versioned
[customer-support manifest](../../benchmark/scenarios/README.md) and a fixed
synthetic help desk. The seed selects the benchmark task identity. One
logical millisecond orders each scheduled observation. Sandbox tool calls
trigger those observations. The benchmark counts new agent effects, while
the desk also checks pre-existing merchant effects, reasons for transfer and
confirmation status. The desk's template supplies the initial request and
channel. Historical timings establish the event order and provenance only.

Keep the entire bundle, source events, receipts and inspection output with
the reviewer. Retain each receipt separately. Verification regenerates the
bundle and reapplies the decisions before replay. A digest detects drift
against a trusted receipt. It cannot authenticate a reviewer or detect
replacement of both the file and the retained receipt. Only the approved
sandbox driver sees a temporary ticket and public tool responses. Never
send the manifest, schedule, service state, answer key or output of
`approved_cases(history, bundle, trusted_receipt)` to the agent. That API
returns private assignment templates for local orchestration. Only aggregate
coverage is intended for sharing after review.

Run the focused tests with `python3 -m pytest -q labs/deployment/tests/test_scenarios.py`.
