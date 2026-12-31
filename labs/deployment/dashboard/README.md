# Should Harbor expand AI support?

**Hold expansion.** In the fictional week, all three workflows resolve 89 of 100 problems durably under normal demand. For order status, 35 of 40 qualify. The service rule requires 36. AI first releases 545 active staff minutes on the original roster, but the desk still pays for every shift.

## Reproduce the decision

From the repository root on Python 3.12 or 3.13, choose a new directory.

```sh
export PYTHONPATH=src
mkdir -p .work
python3 -S -m labs.deployment.dashboard export .work/harbor
python3 -S -m labs.deployment.dashboard verify .work/harbor
```

Open `.work/harbor/dashboard.html` offline. Use Tab to reach the ticket types and Space to expand them. **Download JSON** saves the exact bytes in `dashboard.json` even when the HTML travels alone. Both files work without scripts or network access. Verification rebuilds the files and rejects changed bytes, extra entries and symbolic links.

The export reads only the bundled fictional [plan](../examples/support.json), [operations](../examples/operations.json), [calibration controls](../calibration/README.md) and [prices](../economics/prices.json). JSON records the workload, operations and price digests. Keep partner exports and real-agent comparisons separate. No partner outcome, payroll saving or rollout authorization can be inferred here.

## Read the dashboard

- **Decisions.** Each [support report](../report/README.md) decision uses the ticket type, the workflow and that demand history. A critical error, false closure or absent specialist coverage blocks expansion. Check follow-up, outstanding repeats, evidence gaps and calibration even if the queue clears. A less restrictive recommendation still needs a separate partner review.
- **Roster.** People only, AI drafts and AI first receive the same 100 problems. A one-generalist, one-specialist shift pays 150 hours per skill over 19 days. The outage starts each shift 100 minutes late and pays 125 hours per skill. These are repeated simulations of the same cohort. Never pool the three loads. The initial rush comparison uses the separate six-hour rosters from [staffing economics](../economics/README.md). AI first costs $281.53 per durable fix there versus $346.43 for human service. All three alternatives miss the status target and leave two repeat contacts unserved.
- **Service.** Assigned problems stay in the denominator. A timely verified remedy must hold through seven days without repeat or reopening. A complete follow-up window can still contain a missed repeat. Wait p95 uses measured waits. Reply and resolution breaches can overlap. The refund control tracks one credit with a lost reply. Billing verifies it at minute 16. This separate example adds no assignments.
- **Cost.** The bill pays each minute once. Review covers approval and supervision. Rework covers corrections and repeat work. Other roster charges cover service, escalation and idle time. Cost per durable fix divides the full bill by durable fixes. Ticket-level allocation follows the support report. Money in JSON uses integer USD microdollars. Tables round only for display.
- **Return.** Incremental AI investment is setup plus model calls and ongoing AI overhead over the same 19 days. Tools, QA, review and rework affect net cost because both workflows can incur operating expense. They stay outside the investment denominator. Modeled ROI is 100 × (people-only total − candidate total) / investment. A $500 baseline, $500 candidate including a $50 AI investment and 80 fixes in each arm yield $6.25 per fix and 0% ROI. With a $550 candidate, the desk spends $50 more and ROI is −100%. Suppress ROI for zero investment, unknown costs, zero fixes or unequal durable counts. A blocked workflow remains blocked at any return.
- **Uncertainty.** Only the separate fictional holdout gets a two-sided 95% Wilson interval assuming independent problems. For 9 of 10 order-status cases the interval is 59.58% to 98.21%. JSON uses basis points for intervals and returns. Scenario ranges vary one factor at a time on the original rush roster. An additional five minutes of paid generalist work for each of 15 delayed refunds at $36/hour would add $45 without changing the simulation. This is a separate overtime calculation.

Run `python3 -m pytest -q labs/deployment/tests/test_dashboard.py` with the [test environment](../../../CONTRIBUTING.md#run-the-core-tests) for bill reconciliation, safety gates, tampering, keyboard use and download parity at 320 and 1280 pixels.
