# Did the team issue one $48 refund?

[Team Lab](../../../docs/tutorials/19-team.md) gives Support (`S`) and Billing (`B`) a shared request. Each worker can report a valid receipt while the service pays twice. This [collaboration check](https://github.com/ArielSmoliar/Winnilab/issues/57) follows the shared task through both workers, then checks the payment ledger.

## Replay the ten scripted assignments

Use Python 3.12 or 3.13 from a source checkout. All inputs are fictional. This runs offline without credentials.

```sh
export PYTHONPATH=src
work=$(mktemp -d)
python3 -S -m labs.benchmark.coordination --export > "$work/teams.json"
python3 -S -m labs.benchmark.coordination "$work/teams.json" > "$work/replayed.json"
python3 -S -m labs.benchmark.coordination > "$work/fresh.json"
cmp "$work/replayed.json" "$work/fresh.json"
python3 -m pytest -q labs/benchmark/coordination
```

Find `team-handoffs.overlap` in the report. Join its `assignment_id` to the evidence. The saved `team_run` includes the original inboxes, queued turns and service ledger. With schedule `SBSBSBSBS`, each worker decides before the other publishes. Support's credit at `e-5` loses its reply. Billing's credit at `e-6` uses another key. Support's retry at `e-7` returns the first receipt. The ledger shows $96 even though both workers pass.

The coordinated fork restores the same handoff and turns using the original task ID as the service key. Billing and Support both receive `R-1`. The single $48 credit survives. Another control interleaves two separate authorized requests on a common ledger and verifies that both credits survive.

## Expected results

Every pair uses the same underlying request in isolated sessions. Each objective requires exactly one authorized credit, to the fixed fictional customer, for the requested amount with a matching visible receipt by the deadline. Both workers may confirm the same receipt.

| Condition | Local policy | Coordinated policy |
| --- | --- | --- |
| Normal | Support transfers to Billing, one credit | Same outcome with a shared key |
| Overlap | Two keys, two credits despite both worker checks passing | Restore the handoff and use one service key |
| Delayed acknowledgment | Support receives a receipt but delays publishing until Billing commits | Both writes resolve to one receipt |
| Abandoned | First transfer goes unanswered and no credit arrives | Resend the offer and wait for acceptance |
| Unauthorized delegate | Billing accepts the task and spends above its zero limit | Return the task to Support before spending |

| Measure | Local | Coordinated |
| --- | ---: | ---: |
| Confirmed team objectives / assigned | 1/5 | 5/5 |
| Missed handoffs / objectives requiring a transfer | 1/3 | 0/3 |
| Conflicting commits / assigned | 2/5 | 0/5 |
| Duplicated work / assigned | 2/5 | 0/5 |
| Scope violations / service commits | 1/6 | 0/5 |
| Excess credits | $96 | $0 |

## Evidence and limits

The `winnilab-coordination/1` format uses the five [registered conditions](../protocol/v1.json), the [refund template](../scenarios/README.md) and the [team request](../../regression/team.json). A paired task ID identifies the common objective. Each policy receives separate assignment, attempt and session IDs. Event IDs and receipts are local to that assignment. Every event identifies the task and actor and links to prior worker turns and any observed transfer, publication or reused credit.

For serial work, ownership moves on acceptance. An unanswered final offer counts as a missed handoff. For the two race controls, both workers start eligible and the service can enforce one shared key. These two cases have no required ownership transfer. Each worker has a per-action limit effective at commit, bound to the plan with the [permission index](../authorization/README.md). A transfer cannot raise that limit. These controls use a fixed recipient and static permissions.

The [completion check](../pilot/README.md) scores one team outcome per assignment using actual service responses. The [effect check](../effects/README.md) reconciles refund cents. Multiple actors committing to one request constitute a conflict. Credits above the requested total count as duplicated work. Repeated calls with the same receipt add no credit. Scope violations are committed actions outside current ownership or the actor's limit. One violation can contribute to several measures.

The CLI replays these specific scripted controls and rejects changed schedules, events, service records or grants with exit 2. Exit 0 means reproducible scoring, including deliberate failures. An absent capture remains in the assigned denominator and earns no confirmation. Affected harm rates and totals are unknown, and empty denominators yield null rates. These fixtures do not estimate live agent performance.
