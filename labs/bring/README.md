# Bring your own agent

[Open Reliability Studio](https://arielsmoliar.github.io/Winnilab/demos/m21.html) · [Tutorial 25](../../docs/tutorials/25-reliability.md). Run `winnilab-reliability serve baseline.json candidate.json` with two trusted reservation agents to inject faults, fork at a tool call and export a regression.

[Open workspace](https://arielsmoliar.github.io/Winnilab/demos/m16.html) · [Tutorial 21](https://arielsmoliar.github.io/Winnilab/workspace.html) · Run `winnilab-ide serve` after installing this lab. Add `--agent my_agent:decide` to register a trusted importable [policy](FORKING.md).

[Open Fork Lab](https://arielsmoliar.github.io/Winnilab/demos/m14.html) · [Tutorial 18](https://arielsmoliar.github.io/Winnilab/forks.html) · [Define a scenario](FORKING.md). Restore inventory and agent memory, change one decision and compare the result with a fresh run.

[Explore Living Worlds](https://arielsmoliar.github.io/Winnilab/demos/m122.html) · [Tutorial 16](https://arielsmoliar.github.io/Winnilab/living.html) · [Connect a Python, HTTP or MCP policy](WORLD.md). Replay a synthetic month and trace a $420 purchase back to a stale permission.

[Open Test Runner](https://arielsmoliar.github.io/Winnilab/demos/m121.html) · [Tutorial 15](https://arielsmoliar.github.io/Winnilab/runner.html) · [Use the CLI and MCP tools](RUNNER.md). Reproduce a lost reply, inspect the ledger and save a regression.

**[Service Lab](https://arielsmoliar.github.io/Winnilab/demos/m12.html)** lets you configure stock, tool arguments and reply fields in JSON and compare HTTP with local MCP. [Try Tutorial 14](../../docs/tutorials/14-services.md), [define an inventory](services/README.md) or [connect your client](TRANSPORTS.md).

**Start with [Agent Connect](https://arielsmoliar.github.io/Winnilab/demos/m11.html)** if your Python app accepts a reservation service URL or injectable tools. [Tutorial 13](../../docs/tutorials/13-connect.md) covers configuration, fault injection and CI. After installing the lab, run `winnilab-connect init desk:run` with your own Python entry point. Review `trial.json`, then run `winnilab-connect run trial.json`. The application owns the retry. To confirm a reservation, return a receipt that the service delivered in this trial. If a reply times out, look up the reservation before reporting success. A matching ledger entry alone cannot prove the agent saw the receipt. [See the three example apps](agents11/) and [test results](../../docs/demos/m11-results.md).

## Scripted comparisons for milestones 9 and 10

[Try the browser lab](https://arielsmoliar.github.io/Winnilab/demos/m9.html) · [Tutorial 11](../../docs/tutorials/11-bring.md) · [Results](../../docs/demos/m9-results.md) · [CI](../../.github/workflows/bring.yml)

[Regression Studio](https://arielsmoliar.github.io/Winnilab/demos/m10.html) · [Download a failing test](STARTER.md) · [Verify a whole suite](../../docs/tutorials/12-suite.md)

Start with a question about an observable effect. A receipt arrived, but was a second booking made? Did a personal agent keep spending after a permission change? Was a price increase approved?

Use Python 3.13 in a fresh environment at the repository root. `python -m pip install . ./labs/bring` is enough for Poppy and Muse-style testing. The core debugger does not depend on this lab.

| Target | Bring | What runs |
| --- | --- | --- |
| [Poppy](PERSONAL.md) | `personal(view)`, `enterprise(request)` or both | Two simulated counterparties, seven scenarios, selected approval and retry rules |
| [Muse-style](PERSONAL.md) | `decide(view)` | A fictional month with four settings covering permission, budget and calendar |
| Google ADK 1.28.0 | A plain `Agent` with static instructions, a model name and Python functions | In-memory runner, function calls, responses |
| OpenAI Agents SDK 0.22.2 | A plain `Agent` with static instructions and `function_tool` functions | Runner, local model, tool results |
| [Anthropic Python 2.22.0](ANTHROPIC.md) | A list of client tool definitions | Messages requests and tool results over a mock HTTP transport |

For each SDK, map a read tool and a reservation tool in that order. All declared tools must have a single required string argument named `key`. Use plain functions without custom callbacks, guardrails, handoffs, subagents or hosted tools. Unsupported configurations may be rejected. The examples use simulated services, scripted calls and no live models. Importing Python runs it with your permissions. Use trusted code and fictional data only.

## Run a comparison

```sh
winnilab-bring check docs/demos/m9.json --strict
python labs/bring/example.py docs/demos/m9.json local-report.html
```

[example.py](example.py) runs a Poppy policy against a reference counterparty. The HTML contains the results so a teammate can inspect both runs offline. A custom report cannot export a built-in scenario that silently omits your code.

For the SDK comparison, install all three extras or choose just the target in [Tutorial 11](../../docs/tutorials/11-bring.md).

```sh
python -m pip install './labs/bring[adk,openai,anthropic]'
python labs/bring/sdk_example.py
```

The [locker example](sdk_example.py) uses a custom inventory. In every SDK the caller sees L-1 before the delayed request arrives. Only the final ledger exposes L-2.

## Add an adapter or service

The [experiment contract](bring/experiment.py) supports two ways to extend it.

- Implement `async dispatch(agent, calls, invoke)` as a module or object. For each `(tool_name, key)` route the SDK’s actual invocation to `invoke(name, key)`. Return the list of JSON dictionaries observed through the SDK. The trial rejects missing, extra, reordered or altered calls and responses. Pass your adapter to `run_sdk`.
- Supply `factory` to create a fresh service per trial. Implement `lookup(key)` returning `{"available": 2}`, `reserve(key)` returning `{"status": "confirmed", "receipt": "L-1"}` or `{"status": "full"}`, and `ledger()` mapping committed keys to unique receipt strings. Record every actual effect. A service that overwrites duplicates in its ledger can conceal a failure.

Use `retry_key(original_key)` to substitute your own key strategy. In these bounded scripts a timeout prompts one retry. The local scheduler drains delayed requests before checking the final ledger. The comparison aligns events by step position, so read each clock independently.

## Regression checks

```sh
python -m pip install pytest==9.0.3
python -m pytest -q -o pythonpath= labs/bring/tests
python labs/bring/verify_demo.py
```

Install all three extras first. The verifier blocks outbound connections, recomputes all 35 pairs, checks expected outcomes and compares the generated files byte for byte. Use `--write` only to regenerate reviewed examples. In a project-specific test, assert both an expected failure and a passing change. Reserve `--strict` for enforcing all checks regardless of browser selections.

The Poppy harness covers selected application decisions. It does not exercise authentication, transport or protocol certification. The personal month simulates behavior without accessing Meta software. SDK results measure tool dispatch and service effects under scripted calls. Human adoption and real deployment outcomes remain unverified.
