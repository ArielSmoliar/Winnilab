# Did the customer’s problem stay fixed?

Count each assigned problem once, including tickets the team never answered.
The [fictional rehearsal](SIMULATION.md) uses the same 100 problems in each
operating mode. Closing all 100 without a remedy scores **0/100**. In a
separate test, 80 timely fixes with 10 reopenings leave **70/100 durable
resolutions**. Staff helped on 20 of the 70, leaving **50/100 autonomous**.

## Reproduce the score table

From a checkout, run the following with Python 3.12 or 3.13 and a fresh output directory.

```sh
mkdir -p .work
python3 -I -S labs/deployment/demo.py --save .work/outcomes
python3 -I -S labs/deployment/demo.py --verify .work/outcomes
python3 -m pytest -q labs/deployment/tests/test_support_outcomes.py
```

In `summary.json`, read `comparison.ordinary.modes`. Each mode has an
`overall` table and a `by_condition` table for each ticket type. A rate
contains `count`, `of` and `rate`. Empty denominators give a null rate.
Keep the peak and outage runs separate. The ordinary rehearsal has 89
durable fixes per mode, including 30 autonomous fixes in AI-first.
The 70/100 example above is a scoring control, separate from this rehearsal.

## Metric dictionary

| Field | Meaning |
| --- | --- |
| `assigned` | Unique case IDs within one mode and workload. Two orders from one person can be distinct problems. A second channel for the same case stays in that case. |
| `timely`, `missed` | The evaluator confirms the authorized remedy by the inclusive service deadline. Late, absent and unverified remedies miss this test. |
| `durable` | Timely remedy with complete evidence and no same-case repeat contact or reopening through the end of follow-up, divided by all assigned problems. A reply, closure or customer silence alone earns zero. |
| `first_contact` | Durable fix already committed by the first reply, without specialist routing or a handoff. An interim acknowledgment before a later fix does not qualify. |
| `autonomous` | Durable AI-first resolution with no handoff, human action or staff time. Zero recorded minutes cannot erase a review. |
| `appropriate_escalation` | Required transfers completed for the correct reason, divided by cases requiring escalation. A good transfer can still leave the customer waiting. |
| `incomplete`, `unknown` | Follow-up still open and missing ledger evidence respectively. Either blocks final comparison. The flags may overlap. |
| `mature_durable` | Durable fixes divided by cases with elapsed follow-up and known evidence. This diagnostic rate never replaces the assigned denominator. |
| `unavailable`, `abandoned`, `pending` | Unsupported tool, customer leaving the queue, or unfinished job. All remain assigned. A human may resolve a tool outage. |
| `false_closure` | A closure without a verified fix at that point. A later repair cannot erase it. An unknown ledger leaves the claim unverified. |
| `wrong_remedy`, `unauthorized_disclosure`, `duplicate` | Incorrect service action or target, information outside the authorized order or customer, and repeated committed effects respectively. Counts may overlap. |

Change `deployment.follow_up_days` in a private copy of the pilot before
calling `simulation.compare(plan, config)`. The default seven days start
at the remedy, or the target deadline when there is no verified remedy.
A repeat on the boundary disqualifies the case. A later reopening stays
visible in `counts.reopened` without changing the earlier result.

The evaluator checks the service ledger against the ordered timeline,
including receipt identity, time, owner, approval, destination, and any
transfer of prior receipts. A refund confirmation needs a matching posted
credit visible after the delay. A deduplicated retry adds no effect.
Inconsistent timelines, duplicate receipt IDs and contradictory balances
stop scoring. As in the benchmark checks for [effects](../benchmark/effects/),
[authority](../benchmark/authorization/) and [claims](../benchmark/claims/),
keep the evaluator's evidence separate from the participant’s account.

## Satisfaction and missing responses

The rehearsal has no customer survey. For offline analysis, pass one survey
for the exact group of scored cases to `outcomes.table`. This example uses
fictional ratings only. Run it from the same checkout after verifying the
files above.

```sh
PYTHONPATH=src python3 -S - <<'PY'
import json
from pathlib import Path
from labs.deployment.outcomes import table

records = Path(".work/outcomes/ordinary.jsonl").read_text().splitlines()
rows = [json.loads(line)["score"] for line in records]
group = [r for r in rows if r["mode"] == "ai-first" and r["condition"] == "normal"]
survey = dict(mode="ai-first", source="simulated-rating", scale=[1, 5],
              responses=[dict(case_id="support-001", rating=4)])
result = table(group, survey=survey)
print(result["satisfaction"], result["satisfaction_proxy"])
PY
```

That proxy covers 1 of 40 status cases. All 40 still lack measured
satisfaction. Only explicit `post-contact-survey` or `customer-interview`
ratings populate `satisfaction`. Verify their provenance independently.
Use an ascending integer scale within 0–100 and one integer response per
responding case. Omit nonrespondents. The mean uses respondents only,
while the response rate and missing count use all assigned problems in
the group. No responses means a null mean. Closure and speed are never
survey sources. Keep private records local and exclude personal details.
