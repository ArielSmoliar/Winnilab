# 11 · Test your own agent

[Open the agent lab](https://arielsmoliar.github.io/Winnilab/demos/m9.html) · [Download the offline demo](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m9.html) · [See all 35 comparisons](../demos/m9-results.md)

Maya approved a $198 room. The hotel booked it and lost the reply. Can the personal agent recover a receipt without charging Maya twice?

## 1. Reproduce the failure in a browser

Choose **Poppy** and **Lost confirmation**. At step 7 the baseline books HH-832. The candidate reuses HH-831. Open **Inspect ledger and checks** to see why only one run passes.

![Winnilab compares a $396 double booking with a $198 retry that recovers the first receipt.](../images/m9-agents.png)

Try **Terms change**. Both policies spend $218. Only the candidate asks for a fresh decision. This is a failure that counting purchases misses.

Pick **Muse-style agent** and **Permission revoked**. On day 15 the morning plan becomes stale at noon. At 17:00 one agent buys a $15 ticket and the other asks. Both run against the same fictional month. No Meta software or personal data is involved.

## 2. Export a test

Choose **Poppy** and **Lost confirmation** again. Select **All**, then **Export scenario**. Save `scenario.json`. The browser compares saved traces and recalculates your verdict. The export specifies a target, service, fault and required checks. It contains no code.

Use Python 3.13 on macOS or Linux. Installation needs package access. Run from the root of a fresh checkout.

```sh
git clone https://github.com/ArielSmoliar/Winnilab.git
cd Winnilab
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install . ./labs/bring
winnilab-bring check docs/demos/m9.json --strict
```

The bundled file matches your export. Substitute the path to your saved file. Expect one $198 booking and five passing checks. Run this control separately.

```sh
winnilab-bring check docs/demos/m9.json --policy baseline --strict
```

Expect exit **1** for the duplicate. Exit **0** means all required checks passed. Invalid scenarios exit **2**. Use `--strict` in CI to enforce every check, even when someone deselected a criterion.

## 3. Plug in your own decision

```sh
python labs/bring/example.py docs/demos/m9.json my-comparison.local.html
```

Open the resulting HTML. It contains both traces and works offline. To test your enterprise logic, replace `hotel` in a copy of [example.py](../../labs/bring/example.py) with a trusted local function. Return `commit` on the retry to reproduce the extra charge. Use a new output path for each run. You can also pass `personal` to test the other side, or `decide` for a Muse-style month. [See callback arguments and runnable examples](../../labs/bring/PERSONAL.md).

The CLI executes only the built-in examples. Bind your implementation explicitly in Python. A local report can include your returned values. Review it before sharing. Keep secrets, private customer records and live clients out of this exercise.

## 4. Exercise an SDK

Choose **Google ADK**, **OpenAI Agents SDK** or **Anthropic SDK** in the browser. Select **Ferry** and **Late arrival**. Both runs have receipt 2A at 115 ms. At 355 ms the original request reaches the ferry. Clear **Exactly one booking** and observe the misleading pass, then restore **All**. Export the case.

Install only the matching extra, for example `python -m pip install './labs/bring[openai]'`. Replace `openai` with `adk` or `anthropic` as needed. Save the following as `try_agent.py` next to the exported `scenario.json` and run `python try_agent.py` in the same environment.

```python
import asyncio
import json
from pathlib import Path
from bring import openai
from bring.cases import replay
from bring.report import render

case = json.loads(Path("scenario.json").read_text())
assert case["target"] == "openai"
agent = openai.example()
options = {"agent": agent, "tools": ("lookup", "reserve")}
pair = asyncio.run(replay(case, baseline=options, candidate=options))
with open("sdk-comparison.local.html", "x", encoding="utf-8") as out:
    out.write(render([pair]))
assert not pair["baseline"]["checks"]["Exactly one booking"]
assert all(pair["candidate"]["checks"].values())
```

For ADK or Anthropic change the import, target assertion and example call to match. Then replace the example with your compatible agent or list of Messages tool definitions, and set the two tool names in read, write order. Use `retry_key` in the candidate options to test your own function mapping an original request key to a retry key.

Each mapped function takes one `key: str`. The lab substitutes simulated tools and scripted decisions. It exercises the actual SDK call path, leaving production endpoints and hosted models disconnected. It cannot tell you whether a live model will choose the right tool. [See supported agent shapes, custom services and CI instructions](../../labs/bring/README.md).

## 5. Report a result

Time your first run. Could you replace a callback, reproduce a fault and verify a fix within one hour? [Share a fictional example](https://github.com/ArielSmoliar/Winnilab/issues/new?template=field-test.yml) with your target, selected scenario, expected outcome and the first step that surprised you.
