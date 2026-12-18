# 25 · Did the retry book a second seat?

[Open Reliability Studio](https://arielsmoliar.github.io/Winnilab/demos/m21.html) · [Download the example regression](../demos/m21.json) · [Agent Connect contract](13-connect.md)

The ferry commits one booking, then loses its reply. Your agent has to decide whether to try again. Can you prove how many seats the service actually booked?

## 1. Find the duplicate in your browser

1. Start with **Google ADK**, **Lost reply after commit** and **Call 2 · lookup**. Select the commit at 10 ms. The ledger contains R-1 even though the agent times out at 100 ms.
2. Select the lookup reply at 110 ms. It identifies R-1. The next reservation creates R-2 at 120 ms. A valid receipt can hide a duplicate.
3. Choose **Fork & compare**. The candidate trusts the lookup and returns R-1. Switch between **Baseline** and **Candidate**. The second write disappears.
4. Choose **Export regression**. Save the JSON with the two trusted configurations and the code revision. Try **Normal delivery** to see whether both versions pass without a fault.

![Baseline and candidate reservation ledgers in Reliability Studio](../images/m21-reliability.png)

The public demo contains 30 saved comparisons. Google ADK, the OpenAI Agents SDK and Anthropic Messages execute the [same application logic](../../labs/bring/agents11/booking.py). The model turns are scripted. Each example has two checkpoints and five conditions. Lost replies, stale reads and 150 ms replies trigger duplicates in the baseline. Normal delivery and a dropped first write leave one booking. All 30 corrected branches match fresh executions. These examples measure retry behavior under scripted model turns.

## 2. Run the actual agent locally

From a Winnilab checkout, use Python 3.13. Installation needs access to the package index or a local cache. The examples need no service credentials.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install . './labs/bring[adk]'
cd labs/bring
winnilab-reliability serve connect.json candidate.json
```

Open the printed loopback URL. Select **Delayed reply**, choose **Call 2** and run the baseline. Compare the candidate and export the regression. The live server lets you choose the first attempt of each fault or normal delivery, overriding the file's fault for that experiment. The delayed reply is set to 150 ms. Each action starts a fresh comparison process. Both agents execute and the candidate also runs from scratch. Stop the server with Ctrl+C.

For the other two examples install the `openai` or `anthropic` lab extra and change the `agent` value in **both** configuration copies to `agents11.openai_app:run` or `agents11.anthropic_app:run`. The examples live in this checkout. Run the commands from `labs/bring` so Python can find them.

## 3. Keep a real regression in CI

The following commands use the two reviewed ADK configurations from step 2. Run them in the same directory. Use a fresh filename for each export.

```sh
winnilab-reliability run connect.json candidate.json --after 2 -o trial.local.json --html review.html
winnilab-reliability check connect.json candidate.json --against trial.local.json
```

Use the downloaded file in place of `trial.local.json` to check a browser selection. CI takes the validated fault and checkpoint from that file, even when the configurations specify a different fault. Agent entry points, routes and application parameters come from the trusted configurations. Keep the original baseline available. Check that the comparison reproduces exactly before accepting a changed fixture.

| Command | Meaning |
|---|---|
| `run` | Uses the fault in both configurations. They must agree on the order and fault. Success means a comparison was captured. |
| `check` | Exits 0 for a reproduced passing candidate, 1 for a reproduced failure, 2 for invalid evidence, execution errors or drift, and 3 if either run missed its requested fault. |
| `inspect` | Recomputes both service histories from the saved calls without importing the agents. It cannot attest who generated the file or how the agent decided. |

A teammate with just the optional bring lab can open the saved evidence offline.

```sh
winnilab-reliability inspect trial.local.json --html teammate.html
```

## 4. Connect an existing project

Use trusted Python agents with offline models and the [reservation interface](13-connect.md). The callable must accept the service URL or injected tools and return a status with an optional receipt. Adapt the names and order below to match the project. Run from its root after installing Winnilab and the optional lab into its test environment.

```sh
winnilab-connect init desk:run --url-param endpoint --key order-42 --trip harbor --seats 1 --fault lost_reply -o baseline.json
winnilab-connect init revised_desk:run --url-param endpoint --key order-42 --trip harbor --seats 1 --fault lost_reply -o candidate.json
winnilab-reliability serve baseline.json candidate.json
```

You can also use one callable with different test arguments, as in [connect.json](../../labs/bring/connect.json) and [candidate.json](../../labs/bring/candidate.json). Select a checkpoint before the first changed tool call. The CLI supports any positive number of completed calls. The local browser offers the first two. If either agent skips a required call or changes its operation, key, trip or seat count before the checkpoint, Studio stops. Choose an earlier shared checkpoint if possible.

The service restores its clock, reservations, attempts and fault history. The candidate restarts at its entry point and receives the original replies for the matching calls. Subsequent calls use the restored service. The result must match a fresh candidate run. Within one comparison, all three invocations share a Python interpreter, so avoid mutable module-level state. No live model session, remote system or arbitrary Python process is restored.

**Use fictional data.** Trusted application code runs with your local permissions. The network guard is limited to ordinary Python clients. Use an isolated test environment. Reports include entry points, tool names, order details, call arguments, replies and receipts. Review them before sharing. A digest can detect edits but cannot prove authorship.
