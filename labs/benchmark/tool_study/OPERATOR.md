# Operator log · refund-detectors/1

One automated operator on macOS 26.5.2, arm64, Python 3.12.13, uv 0.11.21,
2026-12-21 UTC. Public synthetic tasks only. No paid calls, developer
participants, vendor services or customer records. Incremental provider
charge was $0 for every local arm. Hardware, engineering and CI costs are
unmeasured.

## Preparation

1. Read the three upstream source trees and project descriptions. Chose
   only the relevant detector modules. Checked out source instead of
   installing CLIs, servers or optional framework packages. Veris stayed
   documentation-only. No blocked public source installations. Initial
   network and default cache restrictions required permission for downloads
   and a new local cache. Those preparatory steps were untimed.
2. Using a fresh Python environment and empty shared uv cache, installed
   binary packages with `uv pip install --only-binary :all:` in the order
   below. Wall seconds come from shell `time`. The environment, cache and
   packages are shared. These numbers cannot be summed into per-product
   installation times. The pins include transitive dependencies.
3. Committed [selection and rules](PLAN.md) at `a11c29a`. Re-fetched each
   pinned tree with [sources.py](sources.py). Fetch includes directory
   creation, init, shallow fetch and detached checkout. Verified clean
   revisions, import paths and versions before testing. No patch to
   upstream code. Source preparation requires a network connection. The
   archived comparison can be replayed offline after setup.

| Arm | Fetch (ms) | Additional Python setup | Integration |
|---|---:|---|---|
| Winnilab | Already checked out | Standard library | Call #37 scorer with activated trigger |
| AgentPostmortem | 615.063 | pydantic and PyYAML together 1.243 s | Construct scenario, calls and applied effects, execute both oracles |
| AgentFault Lab | 600.759 | Reused pydantic | Translate commit event IDs to sequence numbers and require unique operation and final total |
| Fire Drill | 1740.740 | Standard library | Materialize local SQLite ledger plus JSONL calls, map status lookup and unit amount |
| HTTPX | Package only | 0.743 s | Bind a fresh stateful transport and supply an order-specific count assertion |
| DuckDB | Package only | 2.381 s | Prepare an in-memory SQL assertion |
| Veris | No access provisioned | Unmeasured | No integration attempted |

## Execution

At 02:36 UTC the first dispatch covered Winnilab, AgentPostmortem,
AgentFault Lab, Fire Drill and HTTPX. The proposed SQL substitute was held
back pending confirmation. Preserved both passes for all five.
[Timings](timings_ns.json) record two durations for each case and pass.
`detector_ns` starts before service execution and ends after the decision.
`checked_ns` also includes exact trace comparison and, on faults, the
harness event lookup. Excludes case generation, reference checks, code
writing, setup, serialization and the final replay comparison. The first
case can include imports. The arms share an interpreter and run in fixed
order. No warm-up correction or cross-arm timing inference.

## Future developer trial

No one was timed writing a repair or learning these systems. For **each**
approach follow [the private procedure](../../validation/README.md). Use
fresh environments, different independent developers and a new case. Start
a monotonic clock before install. Record separate elapsed seconds to the
first service-backed result and first activated fault. Then record the
first correct explanation with event IDs, verified repair with a matching
prefix and a later CI run after a change. Preserve wrong answers, reverts,
failed installs, assistance, code changes and costs. Keep unknown values
blank. The public controls cannot validate the 900-second onboarding goal.

## Dispatch addendum · 02:37 UTC

The maintainer approved the preselected DuckDB substitution after the first
five runs and before the SQL arm ran. This confirms the original six-arm
[registration](selection.json) without changing any cases, adapters, measures
or policies. Measure DuckDB in a fresh process, then replay the six arms
together and require exact agreement with every archived non-timing field.
Keep the original first five timings and the first DuckDB timings. DuckDB
is a custom SQL baseline. The commercial comparison remains unmeasured.
