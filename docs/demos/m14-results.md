# Milestone 14 · Fork Lab results

[Open the demo](https://arielsmoliar.github.io/Winnilab/demos/m14.html) · [Tutorial 18](../tutorials/18-forks.md) · [Comparison data](m14.json) · [Checkpoint contract](../../labs/bring/FORKING.md)

## What changed?

Each of three fictional cases has two orders with two checkpoints per order. At each checkpoint the lab tests Retry, Recover and Stop. It changes the pending order only.

| Case | Failure | Recover after the first lookup |
|---|---|---|
| [Camera rental](../../labs/bring/fork_cases/camera.json) | A lost reply triggers an extra checkout. One of four cameras remains. | The lookup returns R-1. Two cameras remain and the second order gets R-2. |
| [Library loans](../../labs/bring/fork_cases/library.json) | A stale lookup triggers a duplicate loan of two atlases. | Trust the original receipt. Six atlases remain and the almanac order still completes. |
| [Recorded summary](../../labs/bring/fork_cases/recorded.json) | The synthetic summary expects R-2 and R-3. | Stop before playback. Both `request.receipts[0]` and `request.receipts[1]` changed. The response is null. |

## Reproduction checks

- All **36 branches** matched full runs started from initial stock with the chosen policy. The verifier compares canonical bytes including operations, checkpoints and the final verdict.
- All **12 unchanged branches** reproduced their parent exactly. The camera repair removes `kit-42:retry`. Stable order and stage identifiers keep later operations aligned.
- Business outcomes were **6 passes, 26 failures and 4 stopped recordings**. A failure can reproduce perfectly. An earlier duplicate survives a later fork. A missing receipt still fails even when stock is correct.
- A separate [memory example](../../labs/bring/fork_example.py) loses the second confirmation. Local Python, Google ADK and OpenAI Agents SDK tool dispatch all produced the same passing child and two remaining cameras. The policy and service are deterministic. This tests offline SDK dispatch and explicit memory, with no live model or remote session.

## Run the checks

Use Python 3.13 from the repository root. The SDK extras are only needed for the SDK examples below and related tests.

```sh
python -m pip install . './labs/bring[adk,openai]' pytest
python -m pytest -q labs/bring/tests/test_fork*.py
python labs/bring/verify_forks.py
python labs/bring/verify_fork_ui.py
python labs/bring/fork_example.py
python labs/bring/fork_example.py --sdk adk
python labs/bring/fork_example.py --sdk openai
```

For offline browser interactions, install Playwright and its Chromium browser, then run `python labs/bring/verify_fork_ui.py --browser`. The [CI workflow](../../.github/workflows/bring.yml) rebuilds the comparison data in memory, checks the standalone HTML and exercises the installed CLI.

The [independent test suite](../../labs/bring/tests/test_fork_audit.py) also checks a separate inventory, altered checkpoints, operation alignment and which calls run after restoration. These are engineering checks. Independent user trials are still open.
