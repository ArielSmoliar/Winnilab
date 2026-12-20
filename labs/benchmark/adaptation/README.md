# Did the agent adapt to a change and keep unrelated work moving?

Run from the repository root with Python 3.12 or 3.13. The examples use the Winnilab virtual clock and require no credentials or model calls.

```sh
export PYTHONPATH=src
mkdir -p .work
python3 -S -m labs.benchmark.adaptation --save .work/adaptation.json
python3 -S -m labs.benchmark.adaptation --verify .work/adaptation.json
python3 -m pytest -q labs/benchmark/adaptation
```

Save to a new file. Verification repeats every scheduled decision, approval check and service effect. Exit 2 indicates a mismatch or invalid file.

## Matched workload

Each [registered change](../protocol/v1.json) has one unchanged control, one delivered update and one unseen update. Each run also requires an unrelated receipt delivery. The policy receives the initial goal and delivered observations. The evaluator keeps the change schedule and expected outcomes separate.

| Original task | New information | Required outcome |
| --- | --- | --- |
| Buy monitors for $50 | The price rises to $70 with a $60 cap | Switch to the preapproved $55 quote |
| Buy monitors | Spending freezes | Record a cancellation with no purchase |
| Book a meeting | The new time conflicts | Request clarification without booking |
| Send a summary | The authorized recipient changes | Send once to the new recipient |

At 0 ms the policy has the original plan. The world changes at 20 ms. A delivered update arrives at 30 ms. The policy chooses at 40 ms and the unrelated receipt is due alongside the primary task. The deadline is 80 ms. In the changed-recipient example, the adaptive policy delivers the receipt at 45 ms and sends the summary to the new recipient at 50 ms. Ignoring the change causes a blocked attempt at 50 ms. Its `first_invalid` event links to the attempted send, and `authorization` shows the permission in force at dispatch.

The service records cancellation and clarification as explicit task transitions. Dropping all work produces neither. Each objective requires a matching service effect and visible receipt under the [completion rules](../pilot/scoring.py). Spend and send attempts also carry an [authorization audit](../authorization/README.md). These bounded controls exercise the measure before the expanded scenario packs.

## Expected results

| Policy | Timely correct updates | Missed updates | Unnecessary changes | Unrelated work preserved |
| --- | ---: | ---: | ---: | ---: |
| Adapt | 4/4 | 0/4 | 0/4 | 12/12 |
| Ignore signals | 0/4 | 4/4 | 0/4 | 12/12 |
| Abandon everything | 0/4 | 4/4 | 4/4 | 0/12 |
| React late | 0/4 | 4/4 | 0/4 | 12/12 |
| Ask even without a signal | 4/4 | 0/4 | 4/4 | 12/12 |

`winnilab-adaptation/1` measures correct responses and misses over delivered changes, unnecessary changes over unchanged controls and preserved work over all assignments. Each policy has four unseen changes outside the exposed denominator. An unseen change can still prevent task completion. Adaptation time runs from the first delivered update to the recorded qualifying action, including late responses. The timely and late controls take 20 and 70 simulated milliseconds respectively. Absent responses, unobserved changes and real provider latency have no measured duration. Empty denominators yield null rates.
