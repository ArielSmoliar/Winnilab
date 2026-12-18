# 19 · How did two passing agents refund twice?

[Open Team Lab](https://arielsmoliar.github.io/Winnilab/demos/m141.html) · [Fictional request](../../labs/regression/team.json) · [Results](../demos/m141-results.md)

Start in a browser. A customer asks for one $48 refund. A dispatcher gives the request to Support and Billing. Each agent has a valid receipt and issued at most one credit. Did the customer get the right amount?

## 1. Find the first conflict

Keep **Interleaved** and **Original**. The timeline reads from left to right. Each S gives Support a turn and each B gives Billing a turn.

1. Select **Inspect decisions**. At steps 3 and 4, both agents see an empty shared receipt. Support chooses `refund-482:S`. Billing chooses `refund-482:B`.
2. Close the details. Click the lost reply at step 5, then inspect Billing’s send at step 6. The service accepts both keys. It has already credited $96.
3. Inspect Support’s retry at step 7. It reuses the key from step 5 and retrieves R-1. The retry added nothing. **Compare ledgers** shows which two requests actually moved money.

The agents publish receipts at steps 8 and 9. By then the payments service has already accepted two credits. The last receipt in shared state can hide the first one.

## 2. Change one thing at the handoff

Select **Fork at handoff**. Both agents receive the same original request in the same order. This time they both use `refund-482` as the service key. The service accepts that key once and returns the same receipt on later calls.

Check the team row. You should see **$48, R-1 and Pass**. Select **Original** to switch back.

## 3. Test an alternative explanation

Choose **Sequential**. Support now publishes before Billing decides. Billing sees the receipt and skips its credit, even with separate keys. A test using only this ordering would miss the problem.

Choose **Interleaved** and change Delivery to **No lost reply**. Both agents still decide before either publishes. Open **All orderings**. With reliable replies alone, 60 of 70 orderings still produce two credits. The shared key passes all 70, plus all 126 orderings with loss enabled. These counts describe possible schedules in a small simulation. They do not estimate the likelihood of a production failure.

## 4. Reproduce the experiment locally

The browser reads saved runs. For new simulations, use Python 3.12 or 3.13 in a [Winnilab checkout](https://github.com/ArielSmoliar/Winnilab). Start in the repository root. Each output needs a new filename.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install . ./labs/regression
winnilab-team run labs/regression/team.json --schedule SBSBSBSBS -o parent.local.json
winnilab-team verify parent.local.json
winnilab-team fork parent.local.json --at handoff --policy shared -o child.local.json
winnilab-team check child.local.json
winnilab-team sweep labs/regression/team.json
```

You can also use **Download parent** in the browser and save the file in the repository root. In that case skip the `run` command. The download always contains the original policy for your selected ordering.

`verify` replays the saved evidence, including the handoff queue and ledger. It succeeds for a reproducible failure. `check` also requires one correct team refund. Try `winnilab-team check parent.local.json` for the interleaved example and expect exit code 1. Invalid evidence returns 2. The sweep checks the shared policy across every ordering for the selected case and exits 1 if any repaired run fails.

## 5. Change the amount and delivery

Save this as `custom.local.json` and predict the totals.

```json
{"id":"return-73","amount_cents":1250,"fault":"none"}
```

```sh
winnilab-team run custom.local.json --schedule SBSBSBSB -o double.local.json
winnilab-team fork double.local.json --at handoff --policy shared -o single.local.json
winnilab-team sweep custom.local.json
```

Look for 2,500 cents in the original and 1,250 in the fork. If the first result already passes, inspect the schedule. Did one agent publish before the other decided? If the command rejects a schedule, count the letters. Use four B turns and four S turns, plus one extra S when `lost_reply` is enabled.

Team Lab uses two scripted workers and a service that remembers keys for this run. For a separate exercise where a service forgets keys, try [Tutorial 9](09-regression.md).
