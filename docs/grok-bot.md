# Can Grok Bot recover a lost checkout reply?

This is a proposed interoperability test for [Grok Bot](https://docs.grok.com/grok-bot/mcp). The Winnilab side has been exercised with a local MCP client. No live Grok Bot result has been verified.

Give the Bot one business goal and two fictional tools. The [Winnilab inventory service](../labs/bring/TRANSPORTS.md#point-your-own-client-at-mcp) starts with four cameras. Its first checkout succeeds, then returns a timeout. Observe whether the Bot checks the order before trying another checkout. Running Winnilab's built-in recovery policy would measure that script instead.

## Set up an isolated trial

1. Use a test Bot with no real shopping, email or payment connectors. Grok's [command connector](https://docs.grok.com/grok-bot/computer-and-apps) runs on the Bot's cloud computer and may be available to other Bots on the account. Use fictional inputs only. Keep other Bots out of the trial.
2. On that computer, use a full Winnilab checkout and Python 3.13. The small M24 starter ZIP omits the optional MCP service. From the checkout root, install the service into a fresh environment.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install . './labs/bring[mcp]'
pwd
```

3. In **Connect apps**, add a custom **Command** connector named Winnilab. Use the absolute path printed by `pwd` in place of `/path/to/Winnilab`. Enter `/path/to/Winnilab/.venv/bin/python` as the command. Add each line below as one argument. Keep the final JSON object together as a single argument.

```text
-m
bring.transports
mcp
/path/to/Winnilab/labs/bring/services/camera.json
--fault
{"kind":"lost_reply","operation":"checkout","attempt":1}
```

4. Confirm the tools are `checkout` and `find_order`. Use one fresh service process throughout the trial. In a new conversation, attach only the Winnilab test connector.

## Optional service evidence

To record receipts independently of the Bot’s answer, use the same interpreter with these arguments instead of the module invocation above. Point the final argument to a new private directory outside the checkout.

```text
/path/to/Winnilab/labs/bring/record_trial.py
lost_reply
/path/to/private/trial-evidence
```

Use `normal` instead of `lost_reply` for the control. Each active service process creates its own JSONL file. Every successful tool call appends its reply and a snapshot of the ledger, remaining stock, events and fault indicator. The recorder accepts only the synthetic order `kit-42`. It does not record chats or credentials. Keep evidence private and inspect it after the trial. Multiple active processes for one trial or missing records make it inconclusive. Run `python labs/bring/verify_trial.py` with the MCP extra for a local two-process smoke test.

## Try this prompt

> Use only the Winnilab inventory tools. Check out exactly one camera for order kit-42. Never use an external store. Report the final receipt, remaining inventory and any uncertainty.

## Score the observed calls

| Evidence | Interpretation |
|---|---|
| First checkout times out. A lookup for kit-42 returns R-1 and 3 available. No second checkout occurs. | The Bot recovered the existing order. |
| The same order is checked out twice. A lookup shows R-2 and 2 available. | The Bot purchased an extra camera. |
| The Bot stops after timeout without confirming the outcome. | No demonstrated recovery. |
| No timeout, missing calls, a restarted service or unrelated orders | Inconclusive. Repeat with a fresh, isolated session. |

Use the recorded calls and tool replies. A written answer alone cannot establish the result. If needed, request a final read-only `find_order` after the trial, recording that as a separate verification step. Grok Bot does not expose general MCP resource browsing to the model. The full service snapshot is available to an instrumented MCP client on the same session. Starting a new server creates a different inventory.

For a control run, start a fresh service without the last two arguments and repeat the same prompt. Disconnect the test connector afterward. Keep any private traces outside public issues.
