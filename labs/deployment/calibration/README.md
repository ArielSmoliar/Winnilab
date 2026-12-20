# Does the human baseline hold up on another week?

Run the fictional example from the root with Python 3.12 or 3.13. The calibration uses local files only. Its report compares predicted and observed service for each ticket type.

```sh
export PYTHONPATH=src
python3 -S -m labs.deployment.calibration
```

The training week contains ten order status requests and five specialist requests. In the second week the team takes slightly longer to handle status requests. A separate example shows what happens when the difference exceeds the limits.

| Order status measure | Prediction | Held-out week | Drift example | Allowed absolute difference |
| --- | ---: | ---: | ---: | ---: |
| Verified remedies | 10 | 10 | 10 | 1 |
| Median wait in minutes | 0 | 0 | 0 | 3 |
| 95th percentile wait in minutes | 7 | 8 | **17** | 5 |
| Durable resolutions | 90% | 90% | 90% | 5 percentage points |
| Staff minutes | 110 | 115 | **210** | 10 |

## Freeze before reviewing the held-out period

Set the source, time windows, minimum sample size, staffing and absolute tolerances in [plan.json](plan.json). Record the printed commitment and code revision in a private review log before collecting validation outcomes. Keep the same alias mapping across windows so overlaps can be detected. The commitment covers the plan, the sorted training records and the service rules. It checks consistency. The operator is responsible for recording when the plan was frozen and keeping validation data separate.

```sh
folder=labs/deployment/calibration
token=$(python3 -S -m labs.deployment.calibration freeze "$folder/plan.json" "$folder/training.json")
python3 -S -m labs.deployment.calibration check "$folder/plan.json" "$folder/training.json" "$token" "$folder/holdout.json"
python3 -S -m labs.deployment.calibration check "$folder/plan.json" "$folder/training.json" "$token" "$folder/drift.json"
```

Exit 0 means all segments meet the declared tolerances. The final command deliberately exits 1 for a failed calibration. Exit 2 means the inputs were rejected. A changed plan or training set requires a fresh commitment and a new, untouched validation period.

## Local data contract

Use synthetic data for rehearsals. Before using any organization’s export, confirm authorization and prepare a sanitized copy in a private directory outside the checkout. Review the source records and retain the mapping separately. Never include conversations, account IDs, raw ticket numbers, names, tokens or arbitrary notes. These controls follow the [incident import](../../evidence/evidence_lab/incident.py) approach of bounded JSON, unique keys, strict field lists and fixed errors. Each UTF-8 file is limited to 1 MiB. The command emits aggregates only. Review even aggregate results for disclosure risk in small groups. The CLI does not upload, retain or erase the operator's files.

Use every field shown in the plan. Declare `source` as `synthetic`, `sanitized-helpdesk` or `sanitized-warehouse`. Set `authorized_use` to `human-baseline-calibration` only when authorized. Set `retention_days` from 1 to 365 and enforce deletion locally. Record `gaps` as an empty list when none are known or list `incomplete-follow-up`, `missing-shift` or `partial-export`. Any declared gap blocks calibration. Break out unsupported gaps for manual review.

The two equal-length windows span 1–56 calendar days each, starting on the same weekday. The first day is included. Leave seven complete days between windows for follow-up. Use a fixed UTC offset and Monday to Friday shifts from 08:00 to 18:00 local time. Pick periods without clock changes. The plan supports one fixed worker count per skill, from 1 to 100. Select the ticket types in scope from the [M27 rules](../examples/support.json). Include all types sharing a queue. Record the minimum cases required per type in **each** window. Use whole numbers for tolerances.

Each [event file](training.json) contains a `cases` array with one row per distinct problem, up to 5,000 rows. Include unresolved and unserved problems.

| Field | Meaning |
| --- | --- |
| `case_id` | Fresh alias such as `c-000023`, unique across both windows |
| `segment` | Ticket type from the plan |
| `arrival` | Local arrival minute with explicit offset, e.g. `2027-01-04T08:03+02:00` |
| `workers` | Staff on duty for that skill. Policy conflicts and specialist exceptions use the specialist pool |
| `touches`, `staff_minutes` | Human touches and total occupied minutes, at least one minute per touch. Both zero for an unserved problem |
| `wait_minutes` | Elapsed minutes before work starts or until the customer leaves |
| `resolution_minutes` | Elapsed minutes from arrival to a verified, authorized remedy for the correct customer. Use `null` if absent. Closure alone does not qualify |
| `follow_up` | `complete` after seven days of observation after remedy or deadline, otherwise `missing` |
| `reopened`, `repeat`, `escalated` | Booleans for reopening, same-problem repeat and transfer to a higher level |

## How the prediction works

The model repeats the training shifts as whole blocks. This preserves bursts and the joint distribution of work duration, remedy delays, reopens, repeat contacts and escalations. It fits hourly arrivals, service time percentiles among served cases, mean touches, reopen and escalation rates. It runs the [skill queue](../capacity.py) with the planned staffing and support priorities, adjusting remedy times by the change in waiting. A job that cannot fit in the shift receives no remedy. The model keeps historical abandonments and their waits fixed. It treats a ticket's combined human work as one same-shift job. It does not model changes to abandonment or escalation behavior when staffing changes.

Throughput counts verified remedies in the window. Wait times use nearest ranks across all arrivals. Durable resolution requires an on-time remedy, complete follow-up and no repeat or reopening, divided by all assigned problems. Missing follow-up is counted explicitly and blocks calibration. A staffing mismatch blocks every type sharing that skill. A missing segment, insufficient sample or any missed tolerance also makes the segment unsuitable for staffing forecasts. Synthetic examples can pass the checks but always remain unsuitable. No report authorizes rollout or a change in headcount.

Run `python3 -m pytest -q labs/deployment/tests/test_calibration.py` for privacy, time separation, queue and drift checks.
