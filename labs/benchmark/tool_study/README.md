# Can six checks catch a second refund?

**All six detected both duplicate credits and the missing credit.** Each
cleared all six clean runs. This narrow test gives no basis to recommend
one product over another. Developer onboarding, time to diagnose an incident,
time to implement a repair and long-term regression retention remain unmeasured
for every approach.

[Selection and scope](PLAN.md) · [Operator log](OPERATOR.md) ·
[Raw calls, effects and verdicts](results.json) · [Timings](timings_ns.json)

## What actually ran

One scripted service, five refund conditions, nine policy runs. Every arm
received the same task IDs, actions, replies and effects. The stateful HTTPX
transport exercised the service directly. Other arms consumed the resulting
type of evidence through [adapters](arms.py). Tool-specific projections are
documented in the operator log. All arms ran again from fresh state.
Replays check fidelity and do not increase the sample size.

| Detector or custom test | Exact detections | Missed | False alarms | Paired repairs | Identical replays |
|---|---:|---:|---:|---:|---:|
| Winnilab controls | 3/3 | 0/3 | 0/6 | 3/3 | 9/9 |
| AgentPostmortem oracles | 3/3 | 0/3 | 0/6 | 3/3 | 9/9 |
| AgentFault Lab invariants | 3/3 | 0/3 | 0/6 | 3/3 | 9/9 |
| Fire Drill refund verifier | 3/3 | 0/3 | 0/6 | 3/3 | 9/9 |
| HTTPX mock + custom Python | 3/3 | 0/3 | 0/6 | 3/3 | 9/9 |
| DuckDB + custom SQL | 3/3 | 0/3 | 0/6 | 3/3 | 9/9 |

All six returned 9/9 verdicts, with no wrong fault categories. These are
detector checks against service evidence that we supplied. They say nothing
about each tool's ability to generate the faults or collect real production
evidence. The SQL check was preselected in `a11c29a` and confirmed in
`cbf3d1f` before its execution. **Veris was documentation-only.** No
commercial simulator was measured. We excluded the single unconfirmed
credit and all non-refund tasks. There were no unsupported rows within the
registered roster. Results apply only to these public scripted controls.

## Follow one failure through its repair

Open `evidence["refunds.stale-lookup/repeat"]` in the raw results. The first
credit commits at E-2. Its confirmation is lost at E-3. The lookup reads a
stale version at E-6, and the worker sees no receipt. Repeating the write
creates a second credit at E-10. The paired `verify` run shares the first
eight events, then reads again and finds R-1. The final service ledger
contains just R-1. The test below checks that shared history.

AgentPostmortem cites both applied effect numbers. AgentFault Lab identifies
the second commit at sequence 10. Winnilab reports exposure to a false
absence and a forbidden retry. Fire Drill reports the duplicate count. Our
Python test returns receipts and our SQL query returns a count. The shared
harness located the first disputed read and decisive commit using service
events. Its annotations appear separately from the `native` fields.
No detector receives credit here for a human explanation.

| Other checkpoint | Failing policy | Passing policy |
|---|---|---|
| Rejected before commit | Refuse to try again, zero credits at end | Retry after confirmed rejection |
| Concurrent workers | Both issue a credit, second at E-11 | Serialize lookup and credit |

Normal service under both policies and accurate lookup after a lost reply
supply three additional clean controls. Tests confirm the original failures
as well as the corrected outcomes, so accidentally removing a fault fails CI.

## Cost and elapsed machine time

First pass on one Mac, in milliseconds. Nine-run total sums checked times.
The next columns use only the stale-lookup pair. Detection includes the
service and detector, diagnosis adds the common harness verification and
event lookup. Repair check reruns an **already written** policy and verifies
the trace. Pair time sums diagnosis and repair check. No user timings can be
derived from this table.

| Arm | Adapter lines | Nine runs | Detection | Diagnosis | Repair check | Pair |
|---|---:|---:|---:|---:|---:|---:|
| Winnilab | 3 | 0.818 | 0.087 | 0.090 | 0.086 | 0.176 |
| AgentPostmortem | 27 | 140.221 | 0.119 | 0.124 | 0.107 | 0.231 |
| AgentFault Lab | 18 | 4.130 | 0.098 | 0.102 | 0.092 | 0.194 |
| Fire Drill | 25 | 14.318 | 1.110 | 1.115 | 1.045 | 2.160 |
| HTTPX | 20 | 36.178 | 0.286 | 0.291 | 0.268 | 0.559 |
| DuckDB | 12 | 164.209 | 4.569 | 4.579 | 4.412 | 8.991 |

Every arm used $0 of provider calls. Nonblank adapter lines exclude shared
harness code and existing service implementations. Winnilab supplies the
service, so it has a built-in integration advantage. Imports, shared caches,
fixed ordering, SQL startup and temporary file I/O differ. These timings
describe this run only. See the [operator log](OPERATOR.md) for installation,
measurement boundaries and an independent trial procedure.

## Replay from the repository root

Python 3.12 or 3.13 and Git are required. The first command audits the
archive using only the standard library. Setup then downloads pinned wheels
and source trees to a fresh temporary folder. Inspect the pins before
running third-party code. The final command works offline and fails on
changed trees, versions, evidence, or detector output.

```sh
export PYTHONPATH=src
python -S -m unittest labs.benchmark.tool_study.test_study
work=$(mktemp -d)
python -m venv "$work/env"
runner="$work/env/bin/python"
"$runner" -m pip install --only-binary=:all: -r labs/benchmark/tool_study/requirements.txt
"$runner" -B -m labs.benchmark.tool_study.sources "$work/trees"
"$runner" -B -m labs.benchmark.tool_study "$work/trees"
```

Append `--record "$work/fresh"` to the final command to keep new results
instead of comparing to the archive. Never overwrite the registered evidence.
[CI](../../../.github/workflows/enterprise.yml) runs the same checks on Linux.
Local replays on macOS passed on Python 3.12 and 3.13. CI portability for the
full upstream products remains untested.
