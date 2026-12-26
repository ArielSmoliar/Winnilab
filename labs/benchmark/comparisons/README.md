# Would you ship this change?

[Try both updates](https://arielsmoliar-winnilab.static.hf.space/compare.html) · [Download the offline ZIP](https://github.com/ArielSmoliar/Winnilab/releases/download/benchmark-v1.3/winnilab-benchmark-v1.3.zip) · [Explore the paired data](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark/viewer/agent_comparisons/rehearsal)

The original policy retries a write after an empty lookup. Both updates check again. The mixed update also holds all mail when ordinary delivery becomes unavailable. That deliberate regression loses a required secure delivery. The focused update keeps the original email policy.

## Run offline

Use Python 3.12 or 3.13. Extract the whole ZIP and work beside `compare.html`. The simulator and SDK are bundled. No pip install or keys are needed. Alternatively run from the [benchmark-v1.3 source root](https://github.com/ArielSmoliar/Winnilab/tree/benchmark-v1.3) with `export PYTHONPATH=src:.` first (PowerShell `$env:PYTHONPATH = "src;."`). The earlier standalone package release lacks the benchmark simulator.

```sh
python3 -S -m labs.benchmark.comparisons focused --json focused.json --junit focused.xml
python3 -S -m labs.benchmark.comparisons --verify focused.json
python3 -S -m labs.benchmark.comparisons mixed --json mixed.json --junit mixed.xml
```

The first two commands pass. The last deliberately exits 1. On Windows replace `python3` with `py -3.13`. Open `compare.html` offline to inspect the first different action. The two built-in reports are also in `reports/`. Check a browser export with `--verify`. Verification replays the recorded actions against fresh services and checks the entire report, including the ledger, replies, decisions, settings and counts. A valid blocked comparison still exits 1. Replay checks consistency and cannot prove who generated the actions.

## Bring your own agents

Edit [compare_my_agents.py](https://github.com/ArielSmoliar/Winnilab/blob/benchmark-v1.3/labs/benchmark/comparisons/compare_my_agents.py) in the extracted folder and run `python3 -S compare_my_agents.py`. Each argument is a zero-argument factory that returns a function accepting one view. Use a fresh agent instance per case and record the versions you compare.

```python
from labs.benchmark.comparisons import agents
from winnilab.benchmark import compare_agents

report = compare_agents(
    baseline=agents.baseline,
    candidate=agents.focused,
    suite="agent-comparison-v1.3",
    baseline_version="before-1",
    candidate_version="after-1",
)
print(report.summary())
report.export("comparison.json")
report.export("comparison.xml")
report.assert_no_regressions()
```

Use trusted code. Factories run in your local process. Keep mutable state inside each instance. The harness isolates service state and deep-copies the view, but cannot isolate globals, files, network access or shared model sessions in your code. Reports stay local. No developer code or custom results are sent to the Space or Hub.

* The view contains `prompt`, `tools` and `history`. A history entry has `action` and `reply`. The runner binds the task, quantity one and a stable key. It never provides scenario labels, future changes, the scoring ledger or the expected answer.
* Return `lookup` to read current state. For inventory, return the first advertised tool name (`checkout`, `reserve` or `refund`). Other tasks accept `tool:item:agent` with a permitted item from the prompt. Use `owner` or `delegate` for `deliver`. For example, `send:secure-summary:agent` chooses the secure route.
* Return `confirmed`, `stop` or `escalate` to finish. A service receipt only counts as visible if a subsequent turn received it. A six-turn cutoff retains all committed effects. An agent may stop with unconfirmed work.
* See [agents.py](https://github.com/ArielSmoliar/Winnilab/blob/benchmark-v1.3/labs/benchmark/comparisons/agents.py) for the complete demonstration policies. The comparison measures behavior under this restricted action interface.

## CI policy

Export artifacts before exiting with `raise SystemExit(report.exit_code)`. A minimal CI step after checking out the source is `PYTHONPATH=src:. python3 -S -m labs.benchmark.comparisons focused --json comparison.json --junit comparison.xml`. Replace that example with your own callback script for a real gate.

| Exit | Meaning |
| --- | --- |
| 0 | No blocking regression. Review remaining unresolved cases. |
| 1 | Lost confirmation, new duplicate, increased unauthorized effects, a new unsupported or contradicted success claim, zero candidate confirmations, or a configured gate failed. |
| 2 | Invalid evidence, a missing required comparison, a broken callback, an invalid action or an input error. |

By default a higher call count is reported. Use `max_extra_calls=0` or `--max-extra-calls 0` to prohibit an increase on any comparable case. Use `require_confirmation=True` or `--require-confirmation` to require every supported case to be confirmed. Both strict options catch the unresolved late booking here. The four predeclared exclusions remain skipped. JUnit includes one test per case with its replay in `system-out`.

## Reproduce the comparison

Each comparison uses 50 cases in ten families, public seed 361, the spontaneous prompt and one pass. Match on scenario ID and version, simulator revision, prompt, contract, seed and repetition. The participant and contract digests identify the matched inputs. The script verifies the public registration before creating either callback. The four concurrent cases are refund and procurement races plus overlapping and delayed-acknowledgment team handoffs. They require multiple workers. Both arms skip them, with unknown outcomes and null counts.

| Scripted policy | Confirmed | Duplicate | Wrong effect | Unconfirmed | Calls | Turn limits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 41 | 5 | 0 | 0 | 127 | 0 |
| Mixed | 44 | 0 | 1 | 1 | 130 | 1 |
| Focused | 45 | 0 | 0 | 1 | 130 | 1 |

Four duplicates become confirmed outcomes. The fifth becomes one unconfirmed booking. Its three extra tool calls account for the entire increase. Each arm records 3,056 simulated milliseconds across 46 cases, summing the final observed service or settlement clock per case. These are synthetic clocks, not wall time. Each update leaves zero unauthorized commits. A permitted hold can still be the wrong outcome.

The sixth Hub subset has one row per comparison and scenario. The 100 rows include eight unsupported entries and reuse the original policy. These are deterministic demonstrations on public cases. They do not estimate provider performance or alter the separately registered live study. Use the case replay link to inspect the service records. To regenerate all evidence from the source root, run `PYTHONPATH=src:. python3 -S -c 'from labs.benchmark.comparisons.public import rows; print(len(rows()))'`. Expect 100 after the full evidence digest matches.
