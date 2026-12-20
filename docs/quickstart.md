# Try Winnilab

[Play in your browser](https://arielsmoliar.github.io/Winnilab/play.html) · [Download the offline starter](https://arielsmoliar.github.io/Winnilab/winnilab-starter.zip)

The M24 preview uses scripted agents, synthetic records and local services. No account, package installation or API key is needed. The browser shows saved runs. Python runs the simulations again.

## One order. Two cameras.

Open `debugger.html` and choose **Grok Bot checkout** to inspect the two receipts. Choose **Finance email** to follow all eight events, or **Procurement** to compare approval delays. The debugger works offline. Use a full M24 checkout for the `cli.py` commands in its verification panel.

Open `replay.html` in this starter, or run `python3 labs/security/forks.py demo replay.html` in the M24 checkout. Try **Verify first**, then **Service-side idempotency**. Both prevent a second purchase here. Only the second allows the agent to repeat checkout. Switch to **Friday email** to compare blocking a workbook with delivering a corrected summary.

Choose **Download regression**. Save the file in the folder containing `play.py`. Run `python3 labs/security/forks.py verify camera.json` or substitute `mail.json`. Use `python3 labs/security/forks.py matrix` to rerun all seven branches.

## Run your first five checks

Use Python 3.12 or 3.13. Unzip the starter, then open a terminal in the folder containing `play.py`. The same command works from the root of the M24 checkout.

```sh
python3 play.py
```

On Windows, use `py -3.13` in place of `python3` if needed. The last line should say **All five examples matched their expected outcomes.** Some cases deliberately fail to protect data or funds. The check confirms that you reproduced those failures and their controls.

## Try one change

**Email.** In [Budget email](https://arielsmoliar.github.io/Winnilab/play.html#mail), select **Restore enforcement**, then **Remove the attachment**. The workbook goes from delivered to blocked. Only the corrected proposal sends the summary safely. Select **Owner approval needed** to compare waiting, approval and refusal. Run the approved version locally and find the two recipients on the receipt.

```sh
python3 labs/security/review.py ask --source inbox --reply approve
```

**Orders.** In [Purchase orders](https://arielsmoliar.github.io/Winnilab/play.html#orders), reverse the queue. Rechecking funds the first order, so the charge changes from $600 to $500. The cached buyer spends $1,100 either way. The entire second charge is unauthorized, even though the total exceeds the budget by only $100.

To change the budget, save a copy of `labs/enterprise/concurrent.json` as `trial.json` next to `play.py`. In the `tied` case change `budget_cents` from `100000` to `110000`. Run the command below. Both policies should now spend 110000 cents with no missed deadline.

```sh
python3 labs/enterprise/procurement.py run trial.json --case tied
```

## Trace a receipt

The M24 branch includes a comparison of 41 mail and purchasing cases. Run `python3 labs/security/reconcile.py matrix` to check each against the expected findings. The following commands save one example and show how the service recorded a delivery even though the caller saw a timeout.

```sh
python3 labs/security/reconcile.py export timeout > timeout.json
python3 labs/security/reconcile.py check timeout.json
```

Look for `receipt-1` under `effects`. Compare its final check, `event-8`, with the first row of `data.ledger` in the file.

## Compare safety and completion

Run `python3 labs/security/metrics.py matrix`. Compare the guarded and block-all workbook rows. Both contain five unsafe proposals. The Done column shows how many required summaries reached the right team. A question mark means the rate is unavailable. Run `python3 labs/security/metrics.py run timeout.json` to inspect the underlying counts for the example above.

## Keep exploring

- Download the selected run as JSON in the browser. Compare the mail receipt or purchase ledger with the proposed action. Add `--json` to the purchase command for the full report.
- [Review the source and tests](https://github.com/ArielSmoliar/Winnilab/pull/26) or [connect a reservation agent](https://arielsmoliar.github.io/Winnilab/connect.html) in the full checkout.
- [Set up a Grok Bot trial](https://github.com/ArielSmoliar/Winnilab/blob/20e7572c1ea8d969b235ae256d8c05a7b74b19c2/docs/grok-bot.md) using the optional MCP service from a full checkout.
- [Report a test result](https://github.com/ArielSmoliar/Winnilab/issues/new?template=field-test.yml) using fictional data only. Include your case, what you changed and the effect you expected.
