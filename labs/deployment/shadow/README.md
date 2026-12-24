# Would the simulator have predicted last week’s support results?

Run a read-only shadow rehearsal before considering a supervised trial.
A shadow policy suggests what to do. The support team keeps the queue,
customer contact and every service action. Only the **human service** forecast
can be compared with the observed outcomes of those actions.

This exercise uses fictional records and an independent scripted answer key.
No partner has approved or reviewed it. [Field validation](https://github.com/ArielSmoliar/Winnilab/issues/76)
remains open. There is no field connector, upload, live mode or provider call.

For a new local export, use the separate [private export guide](private/README.md).
The commands below remain limited to the bundled rehearsal.

## Reproduce the decision

Run from the checkout root on Python 3.12 or 3.13. Pick a new directory for
each export. Review the frozen plan and preserve its printed digest with the
commit SHA before running the comparison.

```sh
export PYTHONPATH=src
mkdir -p .work
token=$(python3 -S -m labs.deployment.shadow freeze)
echo "$token"
python3 -S -m labs.deployment.shadow export "$token" .work/shadow
python3 -S -m labs.deployment.shadow verify "$token" .work/shadow
cat .work/shadow/decision.md
```

| File | What to check |
|---|---|
| `plan.json` | Eligible types, windows, margins, staffing, stop triggers, escalation owners and rollback. Partner approval is empty. |
| `holdout.json` | Advice and review per problem, audit of read access and effects, service forecasts, discrepancies and missing evidence by segment. |
| `drift.json` | Same cases under a slower control. Check the service-time and wait errors. Never add these to the holdout. |
| `rollback.json` | A permitted read, a blocked write and a subsequent human-only case. The control stays outside the sample. |
| `decision.md` | Review sheet for the fictional lead. Keep all handling with people and revise the study. |

Verification reruns the simulator and compares every byte. Exit 0 confirms
a reproduced exercise. Exit 2 rejects a different plan, altered or unexpected
files, a failed control or a reused export path. The digest detects changes
against a separately retained value. It cannot attest to approval or timing.

## Read the results

The [human baseline](../calibration/README.md) repeats the January 4–8, 2027
training shifts to predict the January 18–22 holdout. Count all eligible
problems once, including unresolved cases. The minimum is five per type in
each window. Follow up for seven days after the remedy or deadline. The
[deployment report](../report/README.md) uses a separate 100-problem workload.
Its three operating modes are scenarios for comparison. The shadow study
cannot measure outcomes under an action that nobody took.

* **Order status.** Nine of ten human remedies held up. The policy matched
  all ten reference decisions. The lower 95% confidence limit for agreement
  is 72.25%, below the planned 90%. Matching a decision cannot establish
  durable resolution.
* **Specialist requests.** All five recommendations called for a specialist.
  The lower agreement limit is 56.55%. Missing a mandatory referral stops
  observation immediately.
* **Drift.** The forecast for the 95th percentile wait was seven minutes.
  Observed wait was eight minutes in the holdout and 17 under drift. The
  extra ten minutes exceed the five-minute margin. Staff time rose to 210
  minutes against a forecast of 110 and a margin of ten.

Errors are observed minus predicted. JSON rates and 95% Wilson intervals
use basis points, with 10,000 equal to 100%. All assigned problems remain in
the denominators. Unconfirmed follow-up and missing advice earn no credit
and appear separately. Empty intervals are null. The small examples illustrate
uncertainty under independent sampling. Preregister a design accounting
for shared customers, shifts and clustered outcomes before field use.

## How the read boundary works

Each holdout alias joins one [sandbox](../sandbox/README.md) observation
and a fixed expected action. The policy sees only detached ticket and policy
snapshots. The backing session is revoked before the first suggestion.
The observer checks ownership, closure, events and the service ledger. It
accepts only two named reads and two suggestion labels. A prohibited request,
unsafe suggestion or audit failure cuts off subsequent observations. Unknown
requests, exception text, raw replies and ticket handles never enter the report.

Use trusted code only. This boundary limits simulator capabilities. It cannot
isolate arbitrary Python from the host. The built-in exercise has no credentials,
network or service write path. For the real study, require independently
enforced access controls and verify them against the service audit.

Before any field work use the [private decision template](FIELD_REVIEW.md).
Automated checks cannot replace an independent human review or an authorized
partner. Run `python3 -m pytest -q labs/deployment/tests/test_shadow.py` for
the zero-write, stop, evidence and scoring controls.
