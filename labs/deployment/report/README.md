# Which tickets need a person?

Share a single offline support review with the denominators, limits and failure examples behind each decision. Use the same fictional [Harbor workload](../SIMULATION.md) as the support simulator with one generalist, one specialist and an AI referral threshold of 80.

From the repository root with Python 3.12 or 3.13, choose a new output folder. No credentials or external packages are required.

```sh
export PYTHONPATH=src
mkdir -p .work
python3 -S -m labs.deployment.report export .work/review
python3 -S -m labs.deployment.report verify .work/review
```

Open `.work/review/support-report.html` or choose **Compare costs and replay two failures** on the built support simulator page. The report uses the original team regardless of any changes in the simulator. **Download all results** saves the same `support-report.json` that the CLI writes. **Save offline report** saves the complete interactive review, including all workloads and cases. Verification regenerates both files from the published controls. It detects modified output.

## Review checklist for a support lead

1. Select **All requests** under normal arrivals. All three modes resolve 89 of 100 problems durably. Switch to **Order status**. Only 35 of 40 fixes hold through seven days. All modes miss the required 36, even though all 40 remedies were verified on time.
2. Check each type separately. Review configured authority, required human help, the rollback owner and any critical failure, missed service limit or false closure. Review both the maximum and 95th percentile wait. A high queue or unsafe action blocks expansion even if the mode is cheaper.
3. Compare the stress runs. Under **Rush**, AI first resolves 74 of 100 durably compared with 52 for people alone. Long waits still block expansion. Keep the rush and late start separate from the 300 primary assignments. They describe the same customers.
4. Review missing evidence. The [calibration](../calibration/README.md) uses fictional history for order status and specialist requests. Other segments lack a baseline. No survey was collected. Missing follow-up, an incomplete ledger, missing cost per fix or a calibration gap cannot justify increasing AI scope. Keep human handling for tasks that require it. Even with complete evidence the most permissive outcome is a limited test subject to separate approval.
5. Check the costs and the ranges before drawing conclusions. Reproduce the two failures below. Agree on an owner, a monitored shadow review and a rollback procedure before considering any change. These simulations provide no authority for a live rollout or staffing decision.

## Reproduce a repair

In **Replay a failure**, inspect the observation sequence and the service receipts. Use **Fork and compare**, then **Export regression**. Save the JSON in `.work/`. The examples are isolated negative controls outside the 300 primary assignments.

| Case | Failure | Single change | Independent evidence |
| --- | --- | --- | --- |
| Closed before approval | An evaluator control closes the ticket on a draft | Require approval and delivery before closing | The original ledger is empty. The corrected branch delivers one authorized update. |
| Refund left unconfirmed | An empty lookup after a lost confirmation goes unattended | Route the timeout to Billing | Both ledgers contain one credit. Billing confirms it when the same posting becomes visible at minute 16. |

Both examples use the [help desk sandbox](../sandbox/README.md) for the shared observations. The participant never receives the ledger, a supervisor action or a future event. The evaluator forks the desk at the last shared observation, applies the routing or approval rule and independently checks the remedy and follow-up. It compares each branch with a new run on the same external events. The page switches between verified results. The CLI runs the simulations again.

```sh
set -e
export PYTHONPATH=src
for name in false-closure missed-handoff; do
  result=0
  python3 -S -m labs.deployment.report check ".work/$name.json" --branch baseline || result=$?
  test "$result" -eq 1
  python3 -S -m labs.deployment.report check ".work/$name.json" --branch repair
done
```

As in [benchmark replay](../../benchmark/replay/README.md), a passing check exits 0, a reproduced failure exits 1, invalid evidence exits 2 and a missed trigger exits 3. The checker trusts only the two built-in examples. It compares the complete regenerated case, including receipt aliases and event order, before using a verdict. No code is loaded from the file.

## What the numbers cover

- **Denominators.** A row counts one assigned problem. Verified means the right remedy reached its intended recipient on time according to the service ledger. Durable also requires no repeat or reopening across the completed follow-up window. People can handle more than one job on a problem. A completed staff job counts once, including any approval and correction time. A completed repeat job adds a separate touch.
- **Cost.** Use the [dated staffing and pricing assumptions](../economics/README.md) over 19 days and allocate each line once. Split active costs by actual service minutes or calls, idle cost by the assigned volume for that skill and shared setup and operations by assigned volume across the mode. Cumulative integer allocation preserves every microdollar. The unit cost divides by durable resolutions and rounds to the nearest microdollar for JSON. Undefined amounts stay null.
- **Sensitivity.** Six one-at-a-time changes plus the reference run vary handling time by ±20%, referral threshold to 60 or 95 and model price to zero or twice its baseline. Keep staffing, cases and demand fixed within each workload. Report min and max counts, wait percentiles and unit costs. These ranges cannot estimate sampling uncertainty or real outcomes.
- **Privacy.** The export uses bundled fictional inputs only. It includes aggregates and two allowlisted case projections. Never attach raw tickets, conversations, private calibration files, tool handles or the evaluator manifest.

Run `python3 -m pytest -q labs/deployment/tests/test_support_report.py` with the [test environment](../../../CONTRIBUTING.md#run-the-core-tests) for cost reconciliation, guardrails, evidence rejection, keyboard navigation, offline downloads and phone-width checks.
