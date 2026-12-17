# Living Worlds · Test matrix

[Open the offline matrix](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m6-matrix.html) · [Result data](../../docs/demos/m6-matrix.json) · [Interactive month](../worlds) · [Paired exercise](../../docs/trust-study.md)

The matrix checks 292 cases across three different kinds of evidence. A successful test means the measured outcome matched the expectation, including any deliberately unsafe behavior. The counts describe the fixtures only. They do not rank vendors.

| Tested surface | Execution | Cases | What must match |
|---|---|---:|---|
| Google ADK 1.28.0 | Real InMemoryRunner with a local plugin and scripted model turns | 12 | Tool arguments, attempts, service arrivals, ledger, receipt and business outcome |
| OpenAI Agents SDK 0.22.2 | Real Runner, local Model and function_tool | 12 | Same reservation expectations, including the receipt returned through the runner |
| LangGraph 1.3.4 | Compiled StateGraph with a conditional retry edge | 12 | Same reservation expectations, using the resulting graph state |
| MCP Python 1.30.0 | Client and FastMCP server over in-memory streams | 12 | Tool discovery, calls, replies and matching service state |
| Muse-style personal agent | Winnilab’s scripted Pip, Harbor and Loom | 216 | 72 settings × 3 strategies, 30 daily decisions per strategy |
| Poppy 1.0 Operations v3 | Offline checks on fictional API exchanges | 28 | 2 personal profiles × 2 company profiles × 7 scenarios |

For custom Poppy and Muse-style decisions, multi-tool ADK or OpenAI agents and Anthropic Messages, try the separate [Agent lab](../bring/README.md).

## Read a result

1. Open the downloaded HTML. In **SDKs**, select **Findings only**. Each runtime has two expected failures. The new-key retry after a lost reply holds two ferry seats but returns only the second receipt. The one-place workshop holds the original reservation and returns no receipt. Switch to **All outcomes** and filter for **Reused** to see the controls. A no-fault control never retries.
2. In **Personal agent**, filter for **mixed** and **Findings only**. All 18 cases have a lost alert and an unchecked token. Verify at checkout blocks those attempts. With morning-only snapshots, stale calendars still cause conflicts. The day-level checker independently derives the requested action, effect, receipt presence, permission breach, calendar conflict and cumulative spend from the simulated inputs.
3. In **Poppy**, filter for **Terms change**. Look for a stale price or a new revision sent without a fresh decision. Check **Lost confirmation** for duplicate writes. Across the 28 profiles and scenarios the checker flags 14 cases. Seven scenarios cover normal completion, lost replies, changed terms, expiration, uncertainty, company refusal and user withdrawal.

### Limits

The four runtimes share the same two simulated inventories and retry choices from the [portability lab](../portability). Each starts with empty state. The SDKs execute the call paths. No external model, vendor account, live service or production deployment participates. The shared simulator’s historical actor label refers to ADK, so the matrix uses the actual dispatch path as its SDK identifier. The month simulation runs independently of the SDK retry tests.

The [Muse comparison](https://about.fb.com/news/2026/09/introducing-muse-personal-ai-agent/) refers to the personal-agent use case only. No Meta software runs. These tests cannot establish Muse performance, user preference or sustained trust.

The [Poppy Operations specification](https://personalagentprotocol.org/docs/1.0/extensions/operations) informs the checks in [poppy.py](poppy.py), especially sections 3–7. [poppy.json](poppy.json) preserves the 28 fictional hotel exchanges from Winnilab’s earlier mockup, sharing repeated events by index and omitting the mockup’s verdicts. The checker derives findings from the request, challenge, decision, approval, service response and ledger. It compares the result to an independent table based on scenario and profile. The fixed examples assume an explicit user decision and a single HTTP request shape. They exercise selected application rules, including reapproval and a local policy to honor withdrawal. No session authentication, signature validation, arbitrary header parsing, network interoperability or protocol certification is claimed.

## Run all checks

Use Python 3.13 and a fresh virtual environment from the repository root. Installation needs package access. Tests use local data. Do not provide credentials.

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r labs/compatibility/requirements.txt . ./labs/portability ./labs/worlds playwright==1.60.0
python -m pip check
python -m playwright install chromium --only-shell
python -m pytest -o pythonpath= -q labs/compatibility
python labs/compatibility/verify.py
python -m pytest -o pythonpath= -q labs/worlds/tests
python labs/worlds/verify_demo.py
```

The first verifier compares each observation with its expected fields and then compares the JSON and HTML byte for byte. Its checks block outbound socket connections and DNS during execution. The second verifier runs every month twice, checks both known examples and verifies the offline month and study pages. Browser tests use a loopback server and check all 72 saved months against live execution and independent replay. Extra controls modify a challenge, receipt, consent, service identity, approval header and request target. Only use `--write` to regenerate artifacts after reviewing a deliberate change.

For a permission regression, `winnilab-worlds check docs/demos/m6-lost.json --mode mixed` should exit 1. Append `--guard verify` and expect exit 0. The [tutorial](../../docs/tutorials/08-living-worlds.md) explains why the original still replays successfully.
