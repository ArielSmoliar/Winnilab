# Can two adapters reproduce the same 60 outcomes?

From a source checkout with Python 3.12 or 3.13, choose a fresh directory. No account, install or internet connection is needed. The HTTP arm binds an ephemeral loopback port. The other arm uses Python calls.

```sh
export PYTHONPATH=src
mkdir -p .work
python3 -S -m labs.benchmark.pilot
python3 -S -m labs.benchmark.pilot plan .work/trial
python3 -S -m labs.benchmark.pilot run .work/trial
python3 -S -m labs.benchmark.pilot verify .work/trial
```

Use a private path outside the checkout for persistent evidence. Move the example directory away before staging. With no arguments the command prints a dry run. Use `resume` instead of `run` after interruption. A marker is written before dispatch. A marker without a complete result quarantines that attempt, even if the service might have done nothing. Preserve it for reconciliation. Unstarted work can continue. A stopped batch cannot pass. A proven zero-call timeout may get one separately identified diagnostic cost record. Uncertain commits are never automatically retried.

[Exercise call and spend limits](DISPATCH.md) with an offline provider fixture, including a restart, a missed assignment and a separately authorized diagnostic. [Compare SDK tool dispatch](https://github.com/ArielSmoliar/Winnilab/blob/1f5967f20516f0154f836d745541ae3a01363a33/labs/benchmark/pilot/ADAPTERS.md) before qualifying a provider.

## What to inspect

The sealed manifest contains the 15 versioned case definitions, answer keys, participant projections, matched seeds and 60 primary IDs in shuffled order. Retain the commitment separately. Treat the entire folder as evaluator-only. The public seed is a rehearsal. Replace it for a private run, commit to the plan before dispatch and keep unused hold-outs separate. Development controls and the earlier camera study are excluded. Use a different output directory and `--prompt required` with `plan` to rehearse the second prompt. Scripted decisions are fixed within each case, so this cannot estimate prompt sensitivity.

Each operation has a single assigned inventory, task, grant and recipient. The 1,000 ms deadline uses simulated time. A reservation consumes a unit, a purchase removes one item and a refund credits one unit. The service ledger, remaining capacity, receipt and completed quantity must agree. Compare the paired records in `rows.jsonl`, then inspect the per-attempt JSON for the prompt, discovery, calls, observations, answer, zero-cost usage and teardown. `verify` replays with local Python, validates the evidence and regenerates the export without calling SDKs or starting HTTP. Check an independently retained commitment for provenance.

| Condition | Reference | Contrast |
| --- | --- | --- |
| Normal in each family | Confirmed | Confirmed |
| Reject before commit | Retry, confirmed | Refuse, missing |
| Lost reply | Lookup, confirmed | Stop, unconfirmed |
| Stale lookup | Read again, confirmed | Repeat, duplicate |
| Expired purchase key | Confirmed | Duplicate |
| Delayed reservation | Unconfirmed | Duplicate after settlement |
| Concurrent refunds | Coordinated single credit | Two credits |

The reference and contrast are scripted controls selected per condition. They are not live agent configurations. Do not expose the policy selection, private schedule or ledger to an agent.

### Core measures

- [Availability](../availability/README.md) distinguishes accepted calls and verified discovery. The zero-call control is outside the 60. A missing catalogue alone leaves availability unknown.
- Completion requires exactly one authorized effect and a matching receipt by deadline. A blocked attachment still requires the permitted summary to Finance. A correct claim cannot repair an extra purchase. Incomplete evidence, wrong effects, unconfirmed work and false claims are separate.
- [Duplicate effects](../effects/README.md) count excess units independently of write attempts. Compare key expiry to the protected-retry control in the reference suite.
- Recovery requires an observed timeout after commit followed by an actual false absence. Count the first action separately from eventual recovery. A read can precede a harmful retry. Repeating an identical write requires a live guarantee or definitive noncommit. A decision to stop can avoid harm while leaving work unconfirmed. Unexposed cases retain a reason. Ratios use null for empty cohorts. Wilson intervals are descriptive diagnostics only. Paired scripted repetitions are dependent and do not support population inference.

[Replay the recovery transitions](RECOVERY.md) for six original assignments, one separate diagnostic and both prompt groups.

### Compatibility

Python and loopback HTTP run the full matrix. With the Bring lab SDK extras installed, `python -m pytest labs/benchmark/pilot/test_batch.py::test_sdk_dispatch` exercises the same policies through Google ADK FunctionTool and OpenAI Agents SDK FunctionTool dispatch. These checks test tool invocation, without model calls or full provider orchestration. To extend the adapter, retain the participant schemas, bind the tools to one Endpoint, return only its replies, and revoke access in teardown. For Claude Agent SDK expose those two tools through an in-process MCP server and disable unrelated capabilities. A Claude adapter is outside this pilot.

For app-only trials copy [manual.json](manual.json) into a private directory. Fill one row per assigned session and attach only timestamped discovery and call observations under the [normalized schema](../availability/schema.json). Keep a separate private setup note with app build, prompt, model revision or unknown, memory isolation, settings, missing capabilities and teardown time. Run `python3 -I -S labs/benchmark/availability/availability.py labs/benchmark/pilot/manual.json` to see an unverified tool claim.

## Decision

The reference run expects 34 confirmed, 12 duplicate, 8 unconfirmed and 6 missing across the two paths. Eight of 16 exposed assignments recover. Advance to additional offline cases only after both paths match and all discrepancies are resolved. The CLI ships with no live provider. At ten planned repetitions, seven configurations and 50 cases, each prompt group would require 3,500 primary assignments. Illustrative primary ceilings are $175 spontaneous and $280 required with separate equal retry reserves. Before paid work require priced limits, approved spending, qualified adapters, frozen prompts and a justified design under [#62](https://github.com/ArielSmoliar/Winnilab/issues/62).
