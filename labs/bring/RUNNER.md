# Run a Winnilab regression from the CLI or MCP

A camera counter has four cameras. Your agent requests one. The checkout succeeds, but the caller never sees the reply. Should it ask for a second camera?

This lab runs two built-in caller policies against a fresh [Service Lab inventory](services/README.md). A coding assistant can discover and control the same test as a developer at a terminal. Both use local HTTP for the simulated inventory. To expose the *inventory itself* to an MCP client, see [service transports](TRANSPORTS.md).

## Reproduce the failure

Use Python 3.13 from the repository root. The MCP extra is optional if you only use the CLI.

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install . './labs/bring[mcp]'
winnilab-runner discover --example > camera-case.json
winnilab-runner validate camera-case.json
winnilab-runner run camera-case.json --save duplicate.json
```

The last command returns **1**, the expected failure. In the JSON report, find `E-2` (the original commit), `E-3` (the lost reply) and the lookup showing `R-1`. The caller retries despite that evidence. The service ledger has two receipts and only two cameras left. Replaying this saved regression will still fail.

## Verify the fix

Keep the same inventory and fault. Change only the caller policy to accept a recovered receipt.

```sh
python - <<'PY'
import json
from pathlib import Path

case = json.loads(Path("camera-case.json").read_text())
case["policy"] = "recover"
Path("recovery.json").write_text(json.dumps(case))
PY
winnilab-runner run recovery.json --save one-camera.json
winnilab-runner check one-camera.json
```

Expect **0**, a single receipt `R-1`, three cameras left and four passing checks. Commit `one-camera.json` alongside your tests and run the last command in CI. The regression contains the case, verdict, format and a SHA-256 digest of the complete report. The check runs a fresh simulation, verifies the digest and returns the observed verdict. A changed result or edited file requires review. A digest detects differences but provides no proof of authorship.

Try setting `attempt` to `2` in `recovery.json`. Run `winnilab-runner run recovery.json` again. A successful first checkout means the second attempt never happens. The evidence is **inconclusive** even though the final count is correct.

## Control the test from a coding agent

Start a local stdio server through the client's MCP configuration. Use the absolute executable path from `command -v winnilab-runner` in the activated environment. A client using an `mcpServers` configuration might use this entry.

```json
{
  "mcpServers": {
    "winnilab": {
      "command": "/absolute/path/to/.venv/bin/winnilab-runner",
      "args": ["mcp"]
    }
  }
}
```

Try this prompt with a client allowed to write a local test artifact.

> Discover the Winnilab tools and validate the example case. Run it. Explain the duplicate using the event IDs. Rerun after changing only policy to recover. Check the receipt and stock. Use save with that case and write its structured result to a new local file one-camera-mcp.json. Check the regression and compare the ledger.

Rerun the client's file with `winnilab-runner check one-camera-mcp.json`. The same case produces the same report through either interface. Event IDs refer to positions within that run.

| MCP tool | CLI equivalent | Result |
|---|---|---|
| `discover({})` | `discover` | Example case, allowed policies, faults and tool descriptions |
| `validate({case})` | `validate CASE` | Inventory tool schemas without starting a service |
| `run({case})` | `run CASE` | Full report, including the portable regression |
| `save({case})` | `save CASE` | Fresh compact regression object for the caller to persist |
| `check({regression})` | `check REGRESSION` | Fresh report after verifying the saved evidence |

The server accepts inline data only. It cannot choose a file, URL, command or policy module. The CLI accepts a JSON path or `-` for standard input (up to 1 MiB). `run CASE --save NEW` also writes the compact regression and refuses to replace an existing file. Use synthetic data because the case and report contain the supplied values.

CLI exit codes are 0 for a pass or successful discovery/validation, 1 for a failed business check, 2 for invalid input, evidence mismatch or execution error, and 3 for an untriggered fault. MCP clients should inspect `structuredContent.verdict` for completed runs, including failures. Invalid requests return a tool error.

## Customize the case

Use `discover --example` as a template. Replace `service` with the contents of your own inventory definition. Set `item`, positive integer `qty` within stock and printable order `key`. Use `write` and `read` to name a debit and lookup when there is more than one choice. Both tools must expose a receipt. The allowed policies are `retry` and `recover`. Choose `normal` with attempt 1, `lost_reply` on a debit or `stale_read` on a lookup. Attempts count from 1 per operation.

Run `python labs/bring/verify_runner.py` to exercise both interfaces, transfer each saved case in both directions and verify the [published reports](../../docs/demos/m121.json). This checks the local client and server with a scripted MCP session. It does not measure how well a particular AI model follows the example prompt.

Both control paths need permission to open a temporary loopback socket on 127.0.0.1. In a restricted environment, an “Operation not permitted” error before the first event can indicate that local sockets are disabled.
