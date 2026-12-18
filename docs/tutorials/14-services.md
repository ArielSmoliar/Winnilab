# 14 · Build a simulated inventory

[Open Service Lab](https://arielsmoliar.github.io/Winnilab/demos/m12.html) · [Service definitions](../../labs/bring/services) · [Results](../demos/m12-results.md)

A rental agent wants **one camera**. The counter has four. Can the agent still leave exactly three available if the confirmation disappears?

## 1. See where the second camera went

In **Camera rental**, keep **Lost reply** and **Retry on mismatch**. Both the HTTP service and the Model Context Protocol (MCP) service recorded two receipts. Expand the three tool calls.

1. `checkout` committed R-1. A simulated timeout hid the confirmation.
2. `find_order` found R-1. That was enough evidence to stop.
3. The caller required both responses to agree. It retried and created R-2.

Select **Recover receipt**. The caller now trusts the successful lookup. Both ledgers keep R-1 and three cameras remain. Switch to **MCP** to inspect the second service's calls. **Export both runs** saves the comparison, including the full event histories.

Choose **Stale read**. Now the write succeeds visibly and the lookup reports nothing. Recovery keeps the write receipt. Try **Library loans** with both policies. A single loan takes two copies, so the duplicate costs two more.

## 2. Run it from scratch

The browser shows saved executions. To run the Python caller with fresh local services, start in the Winnilab repository with Python 3.13 on macOS or Linux. Installation needs package access. The tests use fictional data and need no API key.

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install . './labs/bring[mcp]'
cd labs/bring
winnilab-service services/camera.json --item camera
```

Expect **PASS** for both protocols, R-1 and three cameras left. Each command starts with the same stock and an empty ledger.

Run the failing control separately. Exit code 1 is expected.

```sh
winnilab-service services/camera.json --item camera --fault lost_reply --report before.local.json
```

Expect **FAIL** twice, R-1 and R-2, and two cameras left. The final line says **Runs match** because both transports reproduced the duplicate.

```sh
winnilab-service services/camera.json --item camera --fault lost_reply --policy recover --report after.local.json
winnilab-service services/camera.json --item camera --fault stale_read --policy recover
```

Both commands should pass. Compare the two files under `runs.http.ledger` and `runs.mcp.ledger`. Choose fresh filenames on repeat runs. Existing reports are protected.

## 3. Make your own counter

In the demo choose **Camera rental**, **Lost reply**, **Recover receipt**, then **Configure service**. Rename the item to `tripod`, set stock to 12, rename the debit tool to `rent` and change the receipt field to `slip`. Expand **Service JSON** and download `service.json`. In the activated terminal, change to the directory with that file. Run the command shown in the dialog.

```sh
winnilab-service service.json --item tripod --qty 1 --key kit-42 --fault lost_reply --policy recover
```

Both services should return one receipt and leave **11 tripods**. Change `recover` to `retry` to see two transactions and 10 tripods. The service definition holds the tools, replies and inventory. Command options choose the order, fault and caller policy.

## 4. Connect another client

The example caller performs one debit, one lookup and at most one retry. For a different workflow, [start the HTTP or MCP server](../../labs/bring/TRANSPORTS.md) and have your own client discover the tools and make calls. The [configuration reference](../../labs/bring/services/README.md) explains argument names, reply fields, debit, credit and lookup. Use synthetic data on a trusted machine. The loopback server has no authentication.

Use `--transport http` or `--transport mcp` to isolate one protocol. Add `--fault lost_reply --attempt 2` to target a write the caller never makes under normal delivery. The verdict must be **inconclusive**. CLI exit codes are 0 for pass, 1 for a failed check or differing runs, 2 for setup or execution errors and 3 for an untriggered fault.

The exercise allows one fault per run. Trusting either receipt works for these fresh, isolated orders. It does not establish safety under concurrent writes, multiple faults or a reused order key.
