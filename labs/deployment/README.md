# Plan a customer support pilot

Which tickets can an agent handle, which need review, and what would make you stop?
[Harbor](examples/support.json) is a fictional support desk with 100 customer
problems. Its lead sets permissions and stop criteria before comparing three
ways to handle the same arrivals.

[Run the 300-assignment simulation](SIMULATION.md) with `python3 -I -S labs/deployment/demo.py`.
The demo runs the operating models offline and checks their results against
the plan. The planning commands below use hand-written example observations
to exercise the decision rules independently. No real customers or services
are involved.

[Check resolution and survey scores](OUTCOMES.md). See why closing every ticket can still score zero and how incomplete follow-up affects comparisons.

[Follow an approval and human handoff](HANDOFF.md) across the three modes and verify that a pending refund cannot be issued twice.

[Try a support agent in a fictional help desk](sandbox/README.md) using Python or local HTTP. Check what happens when a confirmation is lost or a person takes over.

[Review deployment decisions by ticket type](report/README.md). Compare costs against service limits, replay a false closure and verify a refund handoff before sharing the offline report.

[Rehearse read-only shadow evaluation](shadow/README.md). Check the human-service forecast against a fictional holdout and stop advice after an attempted write. Field validation still requires partner approval and review.

## Compare two scripted agents on reviewed cases

From the repository root, use Python 3.12 or 3.13 and a fresh destination.

```sh
mkdir -p .work
export PYTHONPATH=src
python3 -S -m labs.deployment.study export .work/harbor
python3 -S -m labs.deployment.study verify .work/harbor
```

Open `.work/harbor/index.html` offline. The companion `study.json` contains
aggregate results only. The verifier rebuilds the walkthrough with the current
code and fictional fixtures. Keep the folder intact for verification.

1. [Generate scenarios](scenarios/README.md) from three fictional training timelines.
   The scripted reviewer approves six variants. The reference control must pass
   each one and the negative control must fail each one before comparison.
2. [Compare agents](matched/README.md) on those six approved configurations.
   Each trial starts with a fresh desk. Check the difference between a repeated
   attempt and a duplicated service effect. No historical agent ran here.
3. [Check staffing](dashboard/README.md) on a separate simulation of 100 problems.
   Compare paid shifts, service limits and costs across operating modes. Its
   staffing results cannot be attributed to the two scripted drivers.

For field work, keep private histories outside this demo. Real-agent evaluation
needs an authorized source and independent review. No step authorizes a pilot.

## Try the plan offline

From the repository root with Python 3.12 or 3.13, run these commands.

```sh
python3 -I -S labs/deployment/pilot.py validate labs/deployment/examples/support.json
python3 -I -S labs/deployment/pilot.py plan labs/deployment/examples/support.json --set stress
python3 -I -S labs/deployment/pilot.py decide labs/deployment/examples/support.json labs/deployment/examples/observations.json
```

Validation reports **100 primary problems and 300 planned primary assignments**.
The second command prints only the 15 stress assignments. Omit `--set stress`
to inspect the primary plan. The last command reproduces [the decision record](examples/decision.json)
using [fictional observations](examples/observations.json). A valid record can
contain a stop. Invalid inputs instead exit 2 with a field and a correction,
and produce no decision.

## Check your baseline

[Calibrate human service](calibration/README.md) against a separate week of fictional support history. Compare predicted and observed outcomes before relying on staffing estimates.

[Compare costs and staffing](economics/README.md) across operating models. Check peak specialist coverage, cost per durable resolution and assumptions that change the decision.

## Read the decision

The first row below explains why a percentage target alone can be misleading.

| Problem | Assigned per mode | Example decision |
| --- | ---: | --- |
| Status (`normal`) | 40 | Stop AI-first. 37/40 durable fixes clear 90%, but trail the human baseline of 39/40 by 5 percentage points. The limit is 3. |
| Missing order | 25 | Stop AI-assisted. Six waiting cases and a 35-minute wait exceed limits of five and 30 minutes. AI-first may open a trace within scope in the rehearsal. |
| Refund timeout | 15 | Defer the assisted comparison. Two problems still need follow-up. Only people may issue refunds. |
| Policy conflict | 10 | Transfer to a human policy reviewer in every mode. |
| Specialist exception | 10 | Keep a specialist responsible in every mode. |

**Within limits** applies only to the named scope. It never grants new powers.
A stop calls for the listed rollback owner to suspend the affected workflow,
route pending work to people and investigate. A human baseline breach requires
a service review. No command changes a live system. Even a clean simulation
cannot establish customer impact or justify staffing cuts. Expansion requires
independent evidence, operator approval, staffed escalation, human override
and a tested rollback.

## Set the boundaries

The [v1 schema](pilot.schema.json) checks shape. The offline validator also
checks the calendar, mix, unique IDs, permission boundaries and mandatory
escalations. Use a new `version` for each plan change. Keep private experiments
outside the checkout. Archive the plan and its printed digest before observing
any outcomes. The digest checks consistency, without proving when a plan was set.

* **Deployment** declares the owner, UTC arrival window (start inclusive, end
  exclusive), enabled channels, service hours, follow-up days and assumed US
  cents per staff hour, supervisor hour, model call and tool call. ISO weekday
  1 is Monday. Outside service hours, arrivals can wait for the next opening.
  Service targets are elapsed minutes from arrival.
* **Support** assigns severity, first reply and resolution targets, permitted
  remedies, escalation triggers, stop criteria and rollback owner to each
  condition. Whole-number percentages must match the primary counts exactly.
  The human list is the full set of authorized remedies. An empty agent list
  denies access. V1 fixes human responsibilities and lets a pilot narrow
  agent permissions.
* **Workload** schedules the same synthetic problems in each mode. Use the
  same starting records, disruptions and customer rules in isolated runs.
  Keep the five simultaneous stress arrivals separate. The five `held_out`
  rows are public examples with different IDs and arrival times for rehearsing
  the split. For a blind run an independent evaluator must replace them
  privately with unseen variants and freeze the resulting plan before testing.

| Mode | Rule |
| --- | --- |
| `human-only` | Staff investigate, decide and act. |
| `ai-assisted` | Agents can propose only listed remedies. A human approves, edits or rejects before any act. |
| `ai-first` | Agents can perform only listed actions. All exceptions go to staff. |

Requests for a person, missing verification, policy conflicts and out-of-scope
work always go to people. Additional triggers include refund timeouts and
untraceable shipments. An empty proposal or action list returns that mode to
human handling. Record provenance per mode as `simulated`, `historical`,
`shadow` or `live`. In shadow mode people retain all production decisions.
The decision rehearsal accepts only simulated inputs.

## Keep evidence comparable

Keep the plan and identifiers evaluator-only. Never put them in a prompt
or tool listing. M26 family `customer-support` and scenario
`customer-support.<condition>` identify the task. One `case_id` follows the
underlying problem across repeat contacts and channels. Each mode receives
a separate `assignment_id` for that case and plan version. The reserved
`attempt_id` denotes the planned first attempt. Later attempts need fresh
IDs under the same assignment and stay outside the primary denominator.

Count a durable fix only after independent verification of an appropriate
remedy within the resolution target and no reopening or repeat contact for
the same problem over the full seven days after the fix. Closing or transferring
a ticket alone earns no credit. Divide by **all assigned primary problems**
of that type. Never include stress cases, held-out variants or retries.

The example uses aggregate counts supplied by the evaluator. It checks
denominators and limits, without verifying individual remedies. Compare each
mode with the matched human baseline. A critical error count, peak queue
depth or longest wait above its maximum triggers an immediate stop. Critical
errors include duplicate or unauthorized remedies and missed mandatory
escalations. If follow-up is incomplete for either side, defer the quality
comparison. Otherwise stop below the durable target or above the allowed
percentage-point drop. Equality is within bounds. Missing thresholds block
the entire decision.

[Invalid fixtures](examples/invalid.json) each change or remove one field in
the sample, with zero-based array positions. Run the regression checks with
`python3 -m pytest -q labs/deployment/tests`.
