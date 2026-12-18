# Connect to a local inventory

Each server starts with one [service definition](services/README.md) and an empty ledger. Restart it to reset stock and attempts. For a built-in comparison of both interfaces, run the last command below. Use the repository root and Python 3.13.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install . './labs/bring[mcp]'
winnilab-service labs/bring/services/camera.json --item camera --fault lost_reply --policy recover
```

The example caller loses its checkout confirmation. It looks up the order and recovers R-1. Both runs should show one transaction and three cameras left. HTTP alone works with the base lab package and `--transport http`.

## Point your own client at HTTP

In one terminal start the fixture.

```sh
python -m bring.transports http labs/bring/services/camera.json \
  --fault '{"kind":"lost_reply","operation":"checkout","attempt":1}'
```

In another terminal copy the printed address into `BASE`, replacing the example port. Send the following requests in order.

```sh
BASE=http://127.0.0.1:54321
curl --noproxy '*' "$BASE/tools"
curl --noproxy '*' "$BASE/tools/checkout" -H 'Content-Type: application/json' \
  -d '{"order":"kit-42","item":"camera","qty":1}'
curl --noproxy '*' "$BASE/tools/find_order" -H 'Content-Type: application/json' -d '{"order":"kit-42"}'
curl --noproxy '*' "$BASE/snapshot"
```

`GET /tools` lists names, descriptions and JSON input schemas. `POST /tools/<name>` takes one JSON argument object of up to 8,192 bytes. A simulated lost reply returns HTTP 200 with `{"status":"timeout"}` after the stock changes. The lookup returns `{"receipt":"R-1","available":3}`. `GET /snapshot` shows state, ledger, events and whether the configured fault fired. Invalid tool calls return HTTP 400.

Use a trusted machine and synthetic data. The server binds to an ephemeral loopback port and rejects foreign Host headers and requests with an Origin header. Other local processes can still access its unauthenticated test data. Press Ctrl+C to stop it.

## Point your own client at MCP

Use an MCP client that launches a local stdio subprocess. Supply the absolute paths to your virtual environment's Python and the service file. For example, the command and arguments for a client that accepts JSON settings are

```json
{
  "command": "/path/to/Winnilab/.venv/bin/python",
  "args": [
    "-m", "bring.transports", "mcp", "/path/to/Winnilab/labs/bring/services/camera.json",
    "--fault", "{\"kind\":\"lost_reply\",\"operation\":\"checkout\",\"attempt\":1}"
  ]
}
```

Initialize the session, call `tools/list`, then use `tools/call` for `checkout` and `find_order` with the same argument objects as above. Read replies from `structuredContent`. The simulated timeout is a normal tool result. Invalid calls set `isError`. The read-only resource `winnilab://inventory/snapshot` exposes a JSON service record via `resources/read`. Keep the same process alive for the whole trial. The MCP server exposes the configured inventory tools only. It uses the Python MCP SDK pinned in [pyproject.toml](pyproject.toml).

## Exercise both from Python

Omit `--fault` for normal delivery or target a lookup with a stale read. A single fault applies to one operation and one numbered attempt. This example checks that a stale reply can hide a valid checkout without changing its ledger.

```python
import asyncio
import json
from pathlib import Path
from bring.transports import connect

config = json.loads(Path("labs/bring/services/camera.json").read_text())
fault = {"kind": "stale_read", "operation": "find_order", "attempt": 1}

async def run(protocol):
    async with connect(protocol, config, fault) as client:
        print(await client.tools())
        sale = await client.invoke("checkout", {"order": "kit-42", "item": "camera", "qty": 1})
        stale = await client.invoke("find_order", {"order": "kit-42"})
        current = await client.invoke("find_order", {"order": "kit-42"})
        report = await client.snapshot()
        assert stale["receipt"] is None and current == sale
        assert report["fired"] and len(report["ledger"]) == 1
        return report

assert asyncio.run(run("http")) == asyncio.run(run("mcp"))
```

Each `connect` block starts and stops a fresh local service. The comparison runs the same sequence against two independent inventories. Only give the agent access to the business tools if the ledger must stay hidden during the test.
