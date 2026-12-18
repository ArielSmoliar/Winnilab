# Milestone 22 · Independent validation status

[Open Validation Lab](https://arielsmoliar.github.io/Winnilab/demos/m22.html) · [Practice data](m22.json) · [Private trial procedure](../../labs/validation/README.md)

**Independent validation is open.** Zero eligible external trials have been reviewed. The published score is **14/18 before and after** this internal rehearsal. The earlier 17/18 controlled AI pilot remains provisional. No independent setup timing or adoption rate is available.

| Dimension | Before | Current | Remaining evidence |
|---|---:|---:|---|
| Integration | 1 | 1 | Independent engineer connects existing ADK and second-framework HTTP agents in 900 seconds each or less, including installation, using test configuration alone. |
| Fault injection | 2 | 2 | Reproduce the four actual triggers and check committed effects against a normal run. |
| Business outcomes | 3 | 3 | Retain ledger and receipt checks. |
| Simulated worlds | 2 | 2 | Independently repeat the population, day-8 fork, 90-day replay and controls. |
| Replay and branching | 3 | 3 | Retain checkpoint and fresh-run equivalence. |
| CI | 3 | 3 | Retain regression status checks and inspect CI evidence. |

## What the rehearsal established

The [verification script](../../labs/validation/demo.py) runs the bundled Google ADK and OpenAI Agents SDK examples with the same scripted booking logic. Each SDK contributes ten matrix runs. The examples have identical results. The setup time shown in the interactive exercise is editable fictional input.

| Condition | First attempt trigger | Final bookings | Agent verdict |
|---|---:|---:|---|
| Normal delivery | None | 1 | Pass |
| Drop before commit | 10 ms | 1 | Pass |
| Lost reply after commit | 10 ms | 2 | Fail |
| Delayed reply | 10 ms | 2 | Fail |
| Stale lookup | 20 ms | 2 | Fail |

With the target moved to the second attempt, neither app makes the targeted call. All eight fault cases across the two SDKs are inconclusive despite ending with one booking. The two normal runs still pass. Across both attempts and both SDKs, the 20 matrix cases produced **6 passes, 6 failures and 8 inconclusive results**.

The Living Worlds controls reproduced [the original data](m122-results.md) across 100 fictional months and 300 policy runs. Cached permission produced 50 unauthorized bookings. Verification eliminated those bookings and missed 30 tasks. Asking eliminated both outcomes and prompted 990 times. These deliberately stressful scenarios cannot predict production frequency or user satisfaction.

The [M21 regression](m21.json) also reproduced a failing baseline and passing fork. Local ADK, OpenAI, HTTP and MCP paths agreed on the scripted world result. The four CI controls distinguished pass, fail, invalid evidence and insufficient activity.

## How to contribute

[Volunteer for the pilot](https://github.com/ArielSmoliar/Winnilab/issues/12) with an existing application. Keep code, raw logs and private evidence out of public issues. Report failed attempts and help alongside successful setups. The [adoption study](../../labs/pilot/README.md) tracks repeat usage separately.
