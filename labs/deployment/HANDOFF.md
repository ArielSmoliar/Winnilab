# Who can send the reply?

A customer asks for a person just as a reviewer approves an order update.
The agent must stop. The desk records the denied action, passes the open
ticket and prior receipts to a human once, and lets the human finish.
A correct handoff alone earns no resolution credit.

| Mode | Who decides | Who applies the remedy |
| --- | --- | --- |
| Human-only | A modeled person | The human owner |
| AI-assisted | A person approves or corrects the current proposal | The agent may apply the reviewed action once while it still owns the ticket and no exception applies |
| AI-first | A scripted agent within the current action permissions | The agent may perform eligible work directly. People take over exceptions |

Unsupported tools, requests for a person, conflicting policies, specialist
cases, uncertain refunds, exhausted retries, low confidence and actions
outside scope require human handling. A new draft, handoff or repeat
contact invalidates the previous review. Execution checks the current
ticket, customer, order, channel, condition, policy version and permissions.
A person taking over a pending refund gets the prior receipt. Repeating
the credit request returns that receipt without adding a second credit.

## Reproduce the comparison

Run these commands from the repository root with Python 3.12 or 3.13.
Choose a new output directory. The demo uses only fictional customers,
scripted agents and modeled staff. It performs no external actions.

```sh
mkdir -p .work
python3 -I -S labs/deployment/demo.py --save .work/ownership
python3 -I -S labs/deployment/demo.py --verify .work/ownership
```

Open `manifest.json` to see one assignment per mode for each of 100 problems.
Filter `ordinary.jsonl` by `trace.world.case_id` to follow a problem through
three isolated desks. Compare the same arrivals, customer behavior, policy
and seed. In `trace.events`, inspect the proposal, human decision, commit,
reply and any handoff. For `support-003`, follow the original merchant credit
through the missing receipt and the eventual human confirmation. Inspect
`score.appropriate_escalation` and `score.durable` separately. Unavailable,
abandoned and pending work stays in the denominator. The peak, outage and
stress runs remain separate.

With test dependencies installed, run the targeted controls.

```sh
python3 -m pytest -q labs/deployment/tests/test_support_authority.py
```

The tests call the desk directly to exercise actions the scripted router
already avoids. They also alter saved evidence to check that a different
handoff reason, omitted outage, unauthorized reply or mismatched count is
caught. The [sandbox adapter](sandbox/README.md) exposes a restricted tool
interface. Approval, evidence and the private case state stay with the
simulator.
