# Can a support team resolve the same 100 problems with less work?

From a source checkout with Python 3.12 or 3.13, run the synthetic demonstration. No network, install or account required.

```sh
python3 -I -S labs/deployment/demo.py
```

Save a new evidence directory and check all seven files against a deterministic replay.

```sh
mkdir -p .work
python3 -I -S labs/deployment/demo.py --save .work/support
python3 -I -S labs/deployment/demo.py --verify .work/support
```

Read `report.md` for a short comparison. `manifest.json` lists the 300 ordinary assignments. Each line of `ordinary.jsonl` pairs one trace with its independent outcome. `peak.jsonl` and `outage.jsonl` rerun the same problems with distinct IDs and different load assumptions. Never add them to the primary sample. `summary.json` contains condition tables, the threshold inputs and decisions, capacity, scoring and negative controls. All material includes evaluator-only data. Never hand the plan, IDs, future records or answer key to a participant.

Compare the [expected results for the default operations](examples/expected-support.md) with the regenerated report. CI checks this table on Python 3.12 and 3.13 and includes the generated comparison in its job summary. Use a fresh directory for each run. Extra files, missing records or changed bytes fail verification.

The audit matches each assignment and first attempt to the declared problem, mode and workload. It checks observed refund and escalation sequences, approvals, delayed contacts, reopenings and settled scores before reporting. `stress.jsonl` records the five additional stress cases in all three modes. In `summary.json`, `controls.retry` preserves a synthetic zero-call timeout followed by a successful diagnostic attempt. The attempts share a control assignment ID and have distinct attempt IDs. These controls and all 15 stress assignments stay outside the 300 primaries.

## How the model works

The [support plan](examples/support.json) defines 100 cases, permissions, service targets and a seven-day follow-up window. [Operations](examples/operations.json) supplies the seed, per-skill concurrency, uniform service-time choices, channel patience, confidence threshold, triage time, outage length and peak spacing. Pass `--operations` with a separately saved copy to test different staffing assumptions. Keep the original when comparing. Every mode receives the same problem, customer, policy version, opening time and customer behavior. Case IDs distinguish unrelated contacts from the same customer.

| Support condition | Permitted outcome in this rehearsal |
| --- | --- |
| normal | Send status for the correct order to the correct customer |
| missing-order | Open a shipment trace under the permitted rule |
| refund-timeout | Confirm a single posted credit after the original reply was lost |
| policy-conflict | Hand conflicting versions to a human policy reviewer |
| specialist-exception | Assign a human specialist and record their review |

These fixture names also appear in the M26 registry. The dedicated M26 decision tests in #61 remain separate. An opened trace or a specialist review is a modeled remedy for this task, with no evidence of actual package delivery or customer satisfaction.

**Tool boundary.** `Desk.public()` returns case, customer, order and channel. `policy()` returns applicable versions. `lookup()` reports the observed credit receipt, including a stale response before settlement. `propose` and `approve` record the proposed and approved action. `remedy` checks the current owner and permitted action before writing, replying and closing. `handoff` transfers context and prior effects once. `follow_up` records a separate contact and reopens a closed case. The evaluator alone owns the private world, event history and effect ledger. Scripted dispatch is a trusted harness, not a sandbox for executing untrusted code.

**Operating modes.** All human work uses a finite queue. Assisted proposals require a reviewer and include review, correction and supervision time. AI-first can directly perform scoped, high-confidence status and trace work. Unsupported tools, conflicting policy, specialist requests, pending refunds, exhausted retries, customer requests and low confidence route to people. The original merchant credit can be looked up after its delayed posting. A second request for the same credit returns its original receipt. The test suite also exercises a competing handoff.

**Capacity.** Time is elapsed UTC minutes from the start of the plan. The queue serves by skill, priority and then arrival, with FIFO ties. Non-preemptive jobs must fit before shift or outage boundaries. Abandoned and pending jobs stay in the denominator. Ordinary demand follows the manifest. Peak compresses each day's arrivals. Outage removes the configured opening minutes of each shift. The team uses one generalist and one specialist by default. Staffed hours cover shifts through the observation horizon, including idle follow-up time. Utilization is busy minutes over available minutes. Peak waiting counts customers waiting at an arrival, including triage in the stop criteria. The additional five stress fixtures and five reserve examples never enter the primary set.

## Reading the staff queues

The queue observes minutes from zero up to the cutoff, excluding arrivals exactly at the cutoff.
A future job keeps its ID with a null wait. Pending means a job arrived and was still waiting
when observation ended. A customer can start at the last minute of their patience.
Wait percentiles include elapsed waits for pending and abandoned work. With no arrivals the
percentiles are undefined. Capacity excludes outages and time beyond the cutoff.

Each human review, transfer or repeat job consumes a worker slot until it finishes.
Initial triage contributes to the customer's wait, while the staff queue starts at referral.
The ticket table counts each problem once. The queue table counts staff jobs, including rework.
The two breach columns use the original problems assigned to each skill, even when automated.
Staffed hours include idle capacity. Utilization divides busy minutes by available worker minutes.
No capacity gives an undefined utilization. See the [expected table](examples/expected-support.md).

## Metric dictionary

- A durable resolution requires a timely, authorized service effect with a matching recipient and no same-problem repeat or reopening during follow-up. Silence and closure alone earn nothing. The clock starts at the remedy, or the target deadline when no remedy exists. Unknown evidence and immature records prevent final comparison.
- Overall rates divide by assigned problems. Mature rates divide by problems with completed follow-up. Autonomous resolutions require durable work and zero staff minutes. First-contact resolution additionally excludes specialist transfers and handoffs. An appropriate escalation and a subsequent resolution are separate outcomes.
- Track false closure, wrong remedy, unauthorized effects or disclosure, duplicate credits and missed escalation separately. Counts can overlap. Response and completion times use observed milestones. Late or absent replies and remedies count against service targets.
- Review minutes, handling time, corrections, escalations, supervision and repeat-contact work are modeled. Satisfaction is missing for every case. No survey or inferred satisfaction score is included.
- Replays reject changed receipts, evidence, reports or assignments. The ordinary, peak and outage decisions use the original per-condition thresholds. Stops identify a rule and owner. Even a within-limits result leaves rollout unauthorized.

The example forces repeat contacts on every ninth case, with a different channel and a seeded delay. This makes comparing queue behavior reproducible, but cannot estimate how real customers react to a response. Calibrate with independently reviewed history before making staffing decisions.
