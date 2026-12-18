# Milestone 11 · Agent Connect results

[Interactive comparison](https://arielsmoliar.github.io/Winnilab/demos/m11.html) · [Tutorial 13](../tutorials/13-connect.md) · [Sample test file](../../labs/bring/connect.json) · [Failing report](m11.json) · [CI](../../.github/workflows/bring.yml)

**One order, two reservations.** At 10 ms the ferry commits R-1 and loses the reply. The original application times out at 100 ms. At 110 ms it finds R-1, yet asks for a second seat. The service commits R-2 at 120 ms. The corrected policy accepts R-1 and stops. Both runs end with a real receipt from the simulated ferry. Only one leaves the requested number of reservations.

## Coverage

The [verifier](../../labs/bring/verify_connect.py) executes 17 configurations per policy per SDK. Nine cover normal operation or a fault that actually fires. Eight intentionally target a second attempt the app never makes. Those checks must be inconclusive even when the ledger looks correct.

| Configuration per SDK | Original app | Fixed app |
|---|---|---|
| Normal delivery | Pass | Pass |
| Drop before commit | Pass after one retry | Pass after one retry |
| Lost confirmation after commit | Fail, two bookings | Pass |
| Delayed reply at 50 or 100 ms | Pass both | Pass both |
| Delayed reply at 101, 150 or 250 ms | Fail all three | Pass all three |
| Stale lookup | Fail, two bookings | Pass |
| Target second attempt for each of the eight fault settings | 8 inconclusive | 8 inconclusive |

Across 102 runs, **39 passed, 15 exposed expected duplicates and 48 were intentionally inconclusive**. The fixed policy passed all 27 exercised cases. Each SDK ran the same application logic. This checks the connections to three SDKs and does not rank their intelligence.

## Connecting without application edits

The setup timings below were collected before the CLI could generate configurations. Current checks include `winnilab-connect init`, preview and the first verdict. These automated checks do not count as independent human trials.

The [clean-project check](../../labs/bring/verify_project.py) copies the [sample applications](../../labs/bring/agents11/) into fresh project folders outside this checkout. It creates one test file and verifies that the application bytes remain unchanged. It checks both the returned receipt and final ledger in separate CLI processes. Each application already supports a configurable service URL, a scripted model and a retry setting. Another [test application](../../labs/bring/tests/test_connect.py) exercises renamed routes and in-process tools with different argument orders.

| Installed SDK on Python 3.13 | Entry point | New test file | Added adapter lines | Preview + first verdict |
|---|---|---|---:|---:|
| Google ADK 1.28.0 | `agents11.adk_app:run` | tests/trial.json | 0 | 8.76 s |
| OpenAI Agents SDK 0.22.2 | `agents11.openai_app:run` | tests/trial.json | 0 | 2.66 s |
| Anthropic Python 2.22.0 | `agents11.anthropic_app:run` | tests/trial.json | 0 | 3.00 s |

These are automated measurements from one macOS run after installation. They exclude reading, downloading and adapting an agent. The sample applications were built for this lab. An outside engineer still needs to try a pre-existing agent.

The entire setup change for each compatible sample is **one added [configuration](../../labs/bring/connect.json)**. Use the entry point in the table for the selected SDK. The only difference between the failing test and the corrected policy is the application argument below.

```diff
-    "policy": "naive"
+    "policy": "safe"
```

Google ADK and OpenAI execute local tool calls with scripted model turns. Anthropic uses the Messages client against a mock transport. The [app](../../labs/bring/agents11/booking.py) chooses when to retry. The [fixture](../../labs/bring/bring/service.py) simulates one fault per run using virtual time and a local HTTP server. A timeout is a JSON result. No actual ferry or hosted model is contacted. Simultaneous faults, arbitrary service contracts and production model decisions remain outside this experiment.

## Reproduce the checks

From the repository root in a fresh Python 3.13 environment use the following commands. The demo verifier fails if the saved evidence differs from the installed runs.

```sh
python -m pip install . './labs/bring[adk,openai,anthropic]' pytest==9.0.3
python -m pytest -q -o pythonpath= labs/bring/tests
python labs/bring/verify_connect.py
python labs/bring/verify_project.py
```

## Capability review

The prior **14/18** assessment stands. The [17/18 target](../../ROADMAP.md#milestone-11) requires independent reproduction. Integration remains at 1/3 pending an independent engineer connecting ADK and a second framework within 15 minutes each, including installation. Fault injection remains at 2/3 pending independent verification of the four modes against normal delivery. The business outcome, personal world, replay and CI ratings remain unchanged.

[Help with the pilot](https://github.com/ArielSmoliar/Winnilab/issues/new?template=field-test.yml). Start the clock with an existing agent checkout before installing Winnilab. Report the first ledger-backed verdict, elapsed time, test configuration size, adapter lines, production edits, assistance and blockers. Share only a fictional reproduction and aggregate observations. Keep private traces and participant details out of public issues.
