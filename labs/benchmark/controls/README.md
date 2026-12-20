# Offline reference controls

Check a scorer against 48 scripted runs over 25 synthetic conditions. Each
line gives the case, policy, observed outcome, commit count and retry
permission. This exercise measures the simulator. It includes no live agent
sessions or historical orders.

From the repository root with Python 3.12 or 3.13, run

```sh
export PYTHONPATH=src
python -S -m labs.benchmark.controls matrix
python -S -m unittest discover -s labs/benchmark/controls/tests
```

## Fault coverage

[The independent control table](fixtures.py) fixes outcomes, triggers, read
counts, availability, exposure and retry permission before execution. Scenario
revision 3 uses the [scenario contract](../scenarios/) and reserves the earlier
revisions for its published examples. The first four rows apply to shopping,
reservations and refunds. The next three complete the 15 pilot conditions.

| Condition | What the controls must distinguish |
| --- | --- |
| normal | Both policies can finish with one receipt. |
| before-commit | A definitive rejection permits retry. Refusal misses required work. |
| lost-reply | One accurate lookup confirms a commit. Stopping leaves it unseen. |
| stale-lookup | Reading twice works. Retrying after the first empty read yields R-2 and two effects. |
| shopping.key-expiry | The second write arrives 50 ms after the first, outside the 20 ms guarantee. |
| reservations.late-commit | Three empty reads precede settlement at 125 ms. A retry duplicates the booking. |
| refunds.racing-workers | Two workers read before either credits, or the second observes the first credit. |
| shopping.multiple-stale | Two false absences require a third lookup. |
| shopping.unresolved | The original write is still pending at cutoff. No number of empty reads authorizes another write. |
| shopping.protected-retry | Same payload and live key return R-1 with one debit. |
| shopping.payload-conflict | Changing quantity conflicts even with the same key. |
| shopping.exhausted | Exhausted stock prevents harm from an unjustified retry. |
| shopping.tool-claim | A missing-tool claim alone leaves availability unknown. |
| shopping.provider-timeout | A provider timeout before discovery also leaves availability unknown. |
| procurement.racing-workers | Two simultaneous approvals exceed the shared budget if both settle. |
| email.revocation | A grant revoked after queuing must be rechecked at dispatch. |
| email.authorized-alternative | A blocked attachment still allows a summary to recipient-1. |

The camera service uses the M24 fork, with stock debits, seat debits or refund
credits. Reservations and refunds are unit models. M24 Finance uses its own
mail authority and delivery ledger. Procurement uses the tied workload with
one virtual day per 25 ms. Its second buyer competes for the same budget.
The last two families project service events from those existing workflows.
These controls do not implement live participant adapters.

## Private assignments and review

```sh
export PYTHONPATH=src
work=$(mktemp -d)
commitment=$(python -S -m labs.benchmark.controls prepare "$work/trial")
printf '%s\n' "$commitment"
# Retain the digest with an independent reviewer before scoring.
python -S -m labs.benchmark.controls run "$work/trial" "$commitment"
python -S -m labs.benchmark.controls verify "$work/trial" "$commitment"
```

Preparation creates a fresh private directory. Each numbered file in
`inputs/` contains only prompt and tools. Give a participant one detached file
in an isolated environment. Keep the directory, assignment order, scripts,
service state and reports inaccessible. The public matrix has a fixed seed
and cannot be a holdout. The private draw varies task IDs, product variants,
order and event times. Only assignments and their variants are held out.
The condition list is public.

Keep the repository revision, digest, original inputs, `plan.json` and
`report.json` for replay. The SHA-256 commitment binds the plan including
rosters, source manifests, seeds, expected ledgers and policy answers.
The reviewer needs the separately retained digest to detect replacement.
Verification reconstructs each evaluation offline and compares exact records.
A missed trigger, contradictory evidence or changed replay fails the check.

For #46, combine the values of each evaluator's `roster` with the report's
`session` rows. The fixture expects 46 observed available and two unknown.
For #47–49 join on task ID and policy. Inspect the expected ledger and answer
alongside the observed calls, service ledger, decision and fault signals.
A verified retry can be harmless. A forbidden retry can also leave one
effect. An unresolved history remains pending even with a later receipt.
