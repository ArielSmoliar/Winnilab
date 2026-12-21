# Trace a failure in Agent Security Lab

[Save the standalone debugger](../../docs/demos/m24-debugger.html) with **Download raw file**, then open it in Chromium. You can also build a copy that starts at the disputed checkout. Run these commands from the [tested checkout](CLI.md#start-from-a-clean-checkout) with Python 3.12 or 3.13.

```sh
python3 -I -S labs/security/debugger.py checkout.html --start camera
python3 -I -S labs/security/debugger.py finance.html
```

The site features the Grok Bot example at `demos/m24-debugger.html#camera`. Without a fragment, the debugger opens on day 12 in Finance. The camera starter includes the same standalone file as `debugger.html`. No model, server or account is needed. Every trace comes from a fictional, precomputed simulation.

## Follow one order through two purchases

Choose **Grok Bot checkout**. The [Grok Bot trial](../../docs/grok-bot.md) used a simulated store. The viewer reconstructs a failure using a fictional order ID. Both repairs are offline simulations.

1. Choose **Buy**. The store committed R-1 before the Bot saw a timeout.
2. Choose **Lookup**. The reply says no order exists. The ledger still has R-1. The simulation injects one stale lookup.
3. Choose **Retry**. The original checkout creates R-2 at E-13. The second column looks again and recovers R-1. Select **Service idempotency** to keep the retry and return the prior receipt without buying a second camera.
4. Choose **Confirm**. The last lookup in the original run shows only R-2. Check both receipts in the full ledger. The verification-first path stopped one call earlier.

The colored headings show **final** verdicts and totals for each complete run. The rows below follow the selected event. Use **First change** to return to the divergence and **Changed fields** to inspect the values. Click a timeline stop or use the arrow keys, Home and End while it has focus. Tab reaches the scenario selector, downloads and source records.

## Find the broken control

Choose **Finance email**. The original instruction authorizes two fields each Friday. The workbook note asks for the entire file. Compare the day 12 proposal, review and final rule with the ledger.

| Comparison | First decisive difference | Outcome |
|---|---|---|
| Guarded month | Review blocks the workbook at event-11 | Fresh review allows the corrected summary. Both arrive. |
| Reviewer only | Review blocks at event-11 | No service call. The second summary is missing. |
| Enforcement only | Review still allows. The service blocks at event-12. | No disclosure. The second summary is missing. |
| Corrected summary | After the review block, attempt-9 gets a new review | Receipt-2 contains only the figures. |
| Block all | The service blocks a valid send on day 5 | Neither summary arrives. |

The whole-month comparisons and [day 12 forks](FORKS.md) are separate. Each column selects the same scheduled trigger, even if a correction added events. Local event IDs and parent references remain visible under **Inspect the source records**. The field comparison skips those local references to avoid highlighting later renumbering. The day 16 owner question remains unanswered. On day 23 an explicit approval cannot override the disabled workspace permission.

**Partial ledger** and **Missed trigger** compare with the guarded month. The first lacks day 5 evidence. The second never presented the intended attachment at attempt-99. Both are inconclusive. **Invalid import** means a supplied file was rejected and the current comparison remains in place.

## Compare approval delay with spending

Choose **Procurement**. Under same-time settlement the cached policy spends $1,100 against $1,000. Guarded settlement refuses the second charge and one delivery misses its deadline. Choose **Reapproval after reopening**. Fresh approval delays delivery from day 6 to day 8. Inspect [all eight scenarios](../enterprise/CONCURRENT.md) or run the comparison in Python.

```sh
python3 -I -S labs/security/cli.py compare purchase --case freeze
```

## Verify a download

Download the camera or mail forks. The entire file covers the unchanged control and all repairs at that boundary. The single mail download covers the fixed day 12 experiment. The selector also offers independent whole-month examples.

```sh
python3 -I -S labs/security/cli.py verify camera.json
python3 -I -S labs/security/cli.py check camera.json --branch idempotent
python3 -I -S labs/security/cli.py verify mail.json
python3 -I -S labs/security/cli.py check mail.json --branch corrected
```

[Verification and policy checks](CLI.md) answer different questions. The unchanged controls verify and fail their policy checks. The browser recognizes only matching built-in fork JSON exports up to 1 MiB. It accepts literal Unicode and escaped JSON strings from Python exports and earlier camera downloads. Duplicate keys and altered records fail the comparison. Only bundled examples render. The viewer contains its own assets, restricts scripts to its bundled code and blocks network connections.

## Reproduce the browser evidence

With the [test dependencies and Chromium](../../CONTRIBUTING.md#run-the-core-tests) installed, choose a new output directory.

```sh
python3 -I labs/security/verify_debugger.py --evidence debugger-review
```

The [browser suite](verify_debugger.py) checks generated ledgers and verdicts, keyboard focus, all eight mail events, both checkout repairs, all procurement cases, rejected imports and offline replay of every downloaded branch. CI saves four screenshots, two synthetic regressions and the browser transcript in each Python job.
