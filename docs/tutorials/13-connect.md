# 13 · Connect an existing reservation agent

[Open Agent Connect](https://arielsmoliar.github.io/Winnilab/demos/m11.html) · [Sample configuration](../../labs/bring/connect.json) · [Results and limits](../demos/m11-results.md)

A traveler asks for one seat. The ferry books it and the confirmation disappears. Your application must decide whether to retry. Can it produce a matching receipt **and** leave exactly one reservation?

## 1. Read a failure without installing anything

Open the demo on **Google ADK → Lost confirmation**. Look at the ferry ledger. The original app returns R-2 and holds two seats. Select the **Reply** at 110 ms. The lookup had already returned R-1 before the second write. Select **Fixed** to see where the app stops.

Switch to **Delayed reply** and compare **100 ms** with **101 ms**. The service still commits at 10 ms. At 101 ms the original app has already timed out. Choose **Second attempt** to target a call neither policy makes under normal delivery. The result is inconclusive even though both ledgers look right.

The browser reads saved SDK executions. [Download the HTML](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m11.html) for offline use. The next step executes Python locally.

## 2. Run the failing ADK example

Use Git and Python 3.13 on macOS or Linux. Installation downloads dependencies. The examples run with fictional data, no API keys and a temporary loopback HTTP server. Use a terminal in a fresh folder.

```sh
git clone https://github.com/ArielSmoliar/Winnilab.git
cd Winnilab
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install . './labs/bring[adk]'
cd labs/bring
winnilab-connect preview connect.json
winnilab-connect run connect.json --report before.local.json
```

Preview checks the configuration, imports the application and checks the function signature without invoking the entry point. Expect the run to print **FAIL**, two reservations and R-2. Exit code 1 means the test caught the duplicate. Open the JSON with **Open report** in the demo. A local report shows observations only. It cannot prove what code ran.

## 3. Change one application setting

Run this in the same terminal. It selects the corrected policy already implemented by the [sample application](../../labs/bring/agents11/booking.py). Everything about the fault stays the same.

```sh
python - <<'PY'
import json
from pathlib import Path
case = json.loads(Path("connect.json").read_text())
case["kwargs"]["policy"] = "safe"
Path("fixed.local.json").write_text(json.dumps(case, indent=2))
PY
winnilab-connect run fixed.local.json --report after.local.json
```

Expect **PASS**, one reservation and R-1. The fixed app accepts a confirmed receipt from either the write or the lookup. It retries when both lack confirmation. This assumes just one fault. A missing reply combined with a stale read would require stronger protection.

For CI, keep the fixed configuration in the test directory and run without `--report`, or choose a fresh report name. Existing files are protected. Exit codes are 0 for pass, 1 for a failed check, 2 for invalid setup or execution error and 3 for a fault that never fired. Treat every nonzero exit as a reason to investigate. To test normal delivery set `"fault": null`.

## 4. Switch SDKs

Select the desired SDK, fault and **Original** or **Fixed** in the browser. Open **Test your agent → Sample app** and download `trial.json` into `labs/bring`. Install the matching extra from the repository root. From `labs/bring`, run `winnilab-connect run trial.json`.

| App | Extra | What executes |
|---|---|---|
| [Google ADK](../../labs/bring/agents11/adk_app.py) | `./labs/bring[adk]` | ADK in-memory session, local model and Python function tools |
| [OpenAI Agents SDK](../../labs/bring/agents11/openai_app.py) | `./labs/bring[openai]` | Agents runner, local model and function tools |
| [Anthropic Messages](../../labs/bring/agents11/anthropic_app.py) | `./labs/bring[anthropic]` | Python client with a mock model transport, tool use and tool results |

Each app calls the same reservation service. A scripted turn requests the operation selected by the application. The app observes the response before choosing its next action. These tests exercise integration and retry behavior. They do not measure a live model’s judgment.

## 5. Point the test at your own project

Use a trusted Python 3.13 application that accepts a local reservation service URL or injectable tools and runs with an offline model. Activate its existing environment. From your project root, install the two packages from the same Winnilab checkout. Replace the paths below with your clone’s paths.

```sh
python -m pip install /path/to/Winnilab /path/to/Winnilab/labs/bring
```

### Keep the original camera checkout

For a lost reply **and** a stale order history, [run the camera trial](../../labs/bring/SHOPPING.md). The shopping callback uses `checkout` and `find_order` directly. In the separate ferry example below the lookup is accurate.

### Map a shopping order to a reservation

The [shopping adapter](../../examples/shopping_adapter.py) lets a fictional shopper use the same simulated tools as the ferry agent. Save [the Python file from the camera example](https://arielsmoliar.github.io/Winnilab/connect.html#shopping-adapter) in a fresh folder, review it and use the environment from step 5. The adapter passes the shopping policy two operations, `buy` and `find`.

| Shopping request | Reservation tool input |
|---|---|
| Order ID `order-42` | `key="order-42"` |
| Product `camera` | `trip="harbor"` |
| Quantity 1 | `seats=1` |

Run these commands from the folder containing `shopping_adapter.py`.

```sh
winnilab-connect init shopping_adapter:run --fault lost_reply --out camera-trial.json
winnilab-connect preview camera-trial.json
winnilab-connect run camera-trial.json
```

The first `buy` calls `reserve`. The booking succeeds, but the reply disappears. The shopper calls `find`, which uses `lookup` with the same three inputs. Expect **PASS**, one reservation and receipt R-1. This example assumes the lookup is current. It tests the shopper’s decision after a lost reply and leaves inventory and payment behavior outside the simulation.

### Generate your first test

For example, suppose `desk.py` provides `run(service_base_url, *, key, trip, seats, mode="standard")`. Substitute your module and function below.

```sh
winnilab-connect init desk:run
winnilab-connect preview trial.json
```

`init` imports your module, inspects the function and creates `trial.json` without calling the agent. The default is normal delivery. The CLI detects `service_base_url` and uses the built-in HTTP routes. Review the file before running. You should see the order only once.

```json
{
  "agent": "desk:run",
  "url_param": "service_base_url",
  "model": "scripted",
  "tools": {"reserve": "reserve", "lookup": "lookup"},
  "kwargs": {},
  "expected": {"key": "order-42", "trip": "harbor", "seats": 1},
  "fault": null
}
```

Change the values in `expected` to your fictional order. The CLI passes those values to required, keyword-compatible parameters named `key`, `trip` and `seats`. It keeps optional defaults and leaves catch-all `**kwargs` alone. Explicit values in `kwargs` take precedence, so you can still send a deliberately different order and verify that the test catches it. The ledger is always checked against `expected`.

```sh
winnilab-connect run trial.json --report normal.local.json
```

For a new case, choose a different output file. The following example uses the original fictional order. For a different order add `--key`, `--trip` and `--seats` or edit the new file.

```sh
winnilab-connect init desk:run --fault lost_reply --out tests/lost.json
winnilab-connect run tests/lost.json --report lost.local.json
```

The [browser demo](https://arielsmoliar.github.io/Winnilab/demos/m11.html) can prepare commands for the selected fault. Choose **Test your agent → My project** and enter your callable. Inspection runs on your machine when you execute the command. Choose **Manual JSON** to download a file with custom fields instead.

### Troubleshoot setup

| What you see | What to do |
|---|---|
| Missing arguments | Supply the listed names in `kwargs`. For the included sample, use `winnilab-connect init agents11.adk_app:run --kwargs '{"policy":"naive"}'` from `labs/bring`. |
| Unknown arguments | Check the accepted names in the error. Remove unsupported options. The sample’s `policy` setting is application-specific. |
| Cannot infer the injection parameter | Add `--url-param endpoint` or `--tools-param actions`, using your actual parameter name. |
| Custom tool names | Use `--reserve book --lookup check` to map the two names explicitly. |
| File already exists | Choose a new filename with `--out`. Reports also require fresh filenames. |

### Service contract

The callable can be synchronous or asynchronous. It must return a dictionary such as `{"status":"confirmed","receipt":"R-1"}`. The app posts JSON such as `{"key":"order-42","trip":"harbor","seats":1}` with content type `application/json` to `/reserve` and `/lookup`. Each reserve creates a new booking. A lookup returns the latest matching receipt or `{"status":"missing"}`. The simulated timeout is `{"status":"timeout"}` with HTTP 200. It does not sleep or force a TCP failure.

Tool aliases add local routes, for example `"tools":{"check":"lookup","book":"reserve"}` also accepts `/check` and `/book`. The two canonical routes remain available. Preview compares module-level `TOOLS` names when present. It cannot infer undeclared HTTP calls. Unrecognized routes cause the run to fail.

For in-process tools replace `url_param` with `"tools_param":"actions"`. The callable receives a dictionary keyed by the original function names. Define the synchronous tool functions in the same module with parameters named `key`, `trip` and `seats` in any order. Winnilab preserves the signatures and injects local replacements. See the [separate application test](../../labs/bring/tests/test_connect.py). Other payloads or a hardcoded provider require a test adapter. Record its size and any production edits.

**Use trusted code and fictional inputs.** Both commands import Python with your permissions. The guard blocks ordinary Python socket connections outside this simulator. It cannot contain arbitrary code, native networking or subprocesses. Run from a clean environment without secrets. Preview prints the configuration. Review reports before sharing.

## 6. Set the fault precisely

The [example](../../labs/bring/connect.json) targets the first reserve. Attempt numbers start at 1 per operation. Times are virtual milliseconds.

| Kind | Operation | Observed behavior |
|---|---|---|
| `before_commit` | reserve | Drop before writing, then time out at 100 ms |
| `lost_reply` | reserve | Commit at 10 ms and lose the response |
| `delayed_reply` | reserve | Schedule a response at `delay_ms` from dispatch. Above 100 ms the client times out first. |
| `stale_read` | lookup | Hide an existing matching receipt during this lookup |

Set `kind`, `operation` and `attempt`. Only `delayed_reply` requires `delay_ms` (10–86,400,000). Older files containing a valid delay for the other faults still work. Attempts range from 1 to 10,000.

```json
{"kind": "lost_reply", "operation": "reserve", "attempt": 1}
```

With `init`, the CLI chooses the operation and defaults to attempt 1. For example, use `--fault delayed_reply --delay-ms 101`. To schedule a stale lookup on the second read, use `--fault stale_read --attempt 2`. If your application makes only one lookup, that case is inconclusive.

**Help measure setup.** Time a fresh attempt from before installation to your first ledger-backed result, even a failure. Track configuration, adapter lines, unsupported features and assistance separately. [Report a fictional reproduction](https://github.com/ArielSmoliar/Winnilab/issues/new?template=field-test.yml) without private code, logs or credentials.
