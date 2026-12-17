# Milestone 10 · Regression Studio

[Open the demo](https://arielsmoliar.github.io/Winnilab/demos/m10.html) · [Tutorial 12](../tutorials/12-suite.md) · [Downloadable report](m10.json) · [Source and replay checks](../../labs/bring/verify_studio.py)

The same 35 synthetic cases run with three policies. Each failing case counts once, even if several checks fail.

| Target | Cases | Baseline failures | Quick fix failures | Full fix failures |
| --- | ---: | ---: | ---: | ---: |
| Poppy decisions | 7 | 6 | 5 | 0 |
| Muse-style month | 4 | 3 | 2 | 0 |
| Google ADK | 8 | 3 | 2 | 0 |
| OpenAI Agents SDK | 8 | 3 | 2 | 0 |
| Anthropic Messages | 8 | 3 | 2 | 0 |
| Total | 35 | 18 | 13 | 0 |

The 105 executions include a rerun of Milestone 9’s baseline and candidate. The additional policy is a partial repair. There are 35 distinct cases.

- **Hotel approvals** · Returning HH-831 prevents a second charge. The partial fix leaves changed terms, expired approval, unknown outcomes, refusal and withdrawal unresolved. The full example enforces approval and recovery rules on both sides.
- **Personal month** · Reading the current permission avoids a $15 purchase after revocation. A stale calendar and budget can still produce unwanted bookings. The full example checks all three at checkout.
- **SDKs** · The partial repair uses one key and rejects repeated writes. It stops the late ferry duplicate but loses the caller’s receipt on both simulated inventories when a reply disappears. The full example returns the stored result on a retry.

The browser reads saved runs. The installed Python lab exercises three SDKs with scripted decisions and local services. The personal month uses fictional logic and no Meta software. Poppy covers selected application decisions, with no claim of wire-level certification. Passing these examples does not establish production reliability.

## Repeat the checks

Install all optional SDK extras with `python -m pip install . './labs/bring[adk,openai,anthropic]' pytest==9.0.3` in a fresh Python 3.13 environment. Run these checks from the repository root.

```sh
python -m pytest -q -o pythonpath= labs/bring/tests
python labs/bring/verify_studio.py
winnilab-suite verify docs/demos/m10.json
```

The [CI workflow](../../.github/workflows/bring.yml) checks report reproduction separately from the verdict. The bundled Poppy quick fix must reproduce exactly and fail the CI check. The full fix must pass. The [starter tests](../../labs/bring/tests/test_starter.py) run each generated project before and after a policy edit.

## What remains open

Measure how long an outside engineer needs to replace a sample decision and verify a fix. Ask a second person to repeat the experiment using reviewed code from the same revision. [Trial guide](../../labs/bring/STARTER.md#run-a-one-hour-contributor-trial).
