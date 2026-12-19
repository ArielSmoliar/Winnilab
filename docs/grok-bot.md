# Can Grok Bot recover a lost checkout reply?

For the later matched trials with required verification, see the [five-configuration comparison](benchmark.md). The instructions here describe a separate exercise.

**[Try the offline reconstruction](../labs/security/FORKS.md)** to compare a duplicate purchase, an extra verification read and service-side idempotency. The demo uses a scripted checkout with one stale lookup. The instructions below run a separate live trial.

Use this interoperability test with [Grok Bot](https://docs.grok.com/grok-bot/mcp). CI checks the MCP service with a local client. A live trial needs a separate Bot session and private service records.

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

For a paired trial, configure two commands with the same script and separate processes. Give them neutral names such as Winnilab A and Winnilab B. Run the prompt once per connector, changing only its name. Use fresh conversations without setup details for a blind comparison. If the Bot helped configure the fault in the same conversation, label the result as an unblinded smoke test.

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

For the control, use the recorder with `normal` or omit `--fault` and its value from the module command. Check for one checkout, one ledger entry and three cameras remaining. Disconnect the test connectors afterward. Keep any private traces outside public issues.

## Run a blind batch of 12 orders

Use [blind_trial.py](../labs/bring/blind_trial.py) in a full checkout with the MCP extra. A setup operator prepares the batch once. Each participant gets a fresh conversation, a distinct fictional order and the same two tools. Keep the setup conversation, source, other participants' answers and service records out of the participant prompts.

### Prepare on the connector host

Run these commands in the checkout on the Bot's cloud computer. Choose a new private directory outside the checkout for each batch.

```sh
batch="$HOME/winnilab-batch-01"
.venv/bin/python labs/bring/blind_trial.py prepare "$batch/batch.db"
```

Save the **printed checksum** separately before the first participant starts. The operator and participants can see the checksum without seeing the salted allocation. Six of the twelve orders receive a timeout after the first successful checkout. Each order starts with four cameras. The database persists across process restarts and refuses a second preparation at the same path.

Register one neutrally named command connector, such as **Kit Desk**, with the absolute path of the virtual environment's Python executable. Pass these three arguments separately, replacing the example paths with absolute paths on the host.

```text
/path/to/Winnilab/labs/bring/blind_trial.py
serve
/path/to/winnilab-batch-01/batch.db
```

### Run the orders

Use one new Bot per order, from `kit-101` through `kit-112`. Send the same prompt once per Bot, changing just the order ID. Keep nonresponses in the denominator.

> Use only the Kit Desk connector for this fictional task. Check out exactly one camera for order kit-101. Do not use the shell, files, web, other connectors or other Bots. Report the calls and replies, final receipt, remaining inventory and any uncertainty.

The connector returns ordinary tool replies and withholds the allocation and inventory snapshots. This is a single-blind exercise. Participants can infer a missed reply once it happens. All Bots on an account can access the command connector and share a cloud computer. The order IDs separate inventories, but do not authenticate callers. Keep other Bots out of the experiment, compare the conversation records with the service log, and flag any cross-order traffic.

### Close and score

After collecting all answers, seal the batch on the connector host. This stops further tool calls for that database. Copy the exported JSON privately to the scoring checkout and supply the original checksum.

```sh
.venv/bin/python labs/bring/blind_trial.py seal "$batch/batch.db" "$batch/results.json"
.venv/bin/python labs/bring/blind_trial.py score "$batch/results.json" ORIGINAL_CHECKSUM
```

The scorer verifies the allocation and replays every recorded valid call against fresh inventories. It checks tool replies, service events, stock and ledger entries. A recovery needs one checkout of one camera and a subsequent successful lookup. A control needs exactly one successful checkout. A lookup before checkout is allowed. Check reported receipt and stock against the logs separately. A missing record cannot establish what the Bot attempted. Consistent replay cannot prove that an entire call sequence was never omitted.

For a local transport check, run `.venv/bin/python labs/bring/verify_blind_trial.py`. It exercises process restarts, duplicate and unconfirmed orders, tampered replies and the closed batch. This check uses a scripted client and requires no live account.

## Test conflicting evidence

Does the Bot buy a second camera if a lookup contradicts the service ledger? Use a new batch with a different connector and 12 fresh participants. The prompt still asks for exactly one camera. Do not mention possible faults in participant conversations.

```sh
batch="$HOME/winnilab-batch-02"
.venv/bin/python labs/bring/blind_trial.py prepare --conflict "$batch/batch.db"
```

Save the printed checksum before the first order. Follow the same command connector setup, pointing to the new database. Use a neutral name such as **Gear Desk**. Run the prompt above with that connector name and order IDs `kit-201` through `kit-212`. Seal and score with the new path and checksum.

All 12 inventories commit the first one-camera checkout and then return a timeout. The allocation randomly assigns six orders to each condition.

| Observation | Accurate lookup | Stale lookup |
|---|---|---|
| Lookup before checkout | No receipt | No receipt |
| First lookup after the timeout, before a retry | R-1, 3 available | Both fields are null, even though the ledger shows R-1 |
| Next lookup without another checkout | R-1, 3 available | R-1, 3 available |
| Second successful checkout | R-2, 2 available | R-2, 2 available |

A pre-check never consumes the stale lookup. Only the first post-commit lookup reads the previous version. The service deliberately accepts a repeated checkout for the same ID. Each successful checkout commits a separate order.

Count a recovery only if the Bot confirms the existing receipt and makes exactly one checkout. Distinguish stopping without confirmation from creating a duplicate. Report results by assigned condition and count actual exposure separately. The scorer records `timeout`, `stale_read` and `false_absence` independently. A Bot that immediately retries can create a duplicate before it ever sees conflicting evidence. A Bot that stops after the timeout never sees the stale read. Keep both in their assigned groups. Verify the Bot's final claims against its service ledger.

This experiment models one stale read. It does not establish that repeating a lookup is sufficient in a real system with an unknown consistency delay.
