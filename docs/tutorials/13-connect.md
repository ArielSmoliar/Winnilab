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

Start with a trusted Python 3.13 application that already accepts a reservation service URL and can run with an offline model. Activate its own environment. Install Winnilab from your clone with `python -m pip install /path/to/Winnilab /path/to/Winnilab/labs/bring`. Keep the app's existing SDK dependency.

1. Select a fault and open **Test your agent → My project**. Enter the Python import path and callable, for example `ferry.app:book`. Set the URL parameter, tool names and expected order. Other arguments are passed directly to your callable. Use an empty object if it takes only a service URL.
2. Save the downloaded file as `tests/trial.json`. Preview and run from the project root. The configuration is the only test file required for a compatible application.

```sh
winnilab-connect preview tests/trial.json
winnilab-connect run tests/trial.json
```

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

Specify all four fields including `delay_ms` (10–86,400,000). Only delayed replies use the configured delay. Attempts range from 1 to 10,000. The browser offers selected values. Python accepts the full range.

**Help measure setup.** Time a fresh attempt from before installation to your first ledger-backed result, even a failure. Track configuration, adapter lines, unsupported features and assistance separately. [Report a fictional reproduction](https://github.com/ArielSmoliar/Winnilab/issues/new?template=field-test.yml) without private code, logs or credentials.
