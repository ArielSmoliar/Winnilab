# Refund detector study v1

Freeze the selection and rules before measuring any detector. This is a public,
descriptive replay of [#37 controls](../controls/) for #39. It is separate from
the [private experiment](../protocol/SCORING.md). There is no holdout, live
agent, proprietary data, human participant or statistical inference here.

## Selection

Use the revisions in [selection.json](selection.json) and
[requirements.txt](requirements.txt). All selected code is publicly accessible.
Test detector components on identical traces. Do not compare full products.

| Approach | Reason and intended interface |
|---|---|
| Winnilab | Local checkout at the registered base. Use the controls scorer to reconcile the service snapshot and receipts. |
| [AgentPostmortem 0.2.0](https://github.com/AgentPostmortem/agentpostmortem/blob/a0e91d359745764fa657e63c31a9167739e18cd2/src/agentpostmortem/oracles/__init__.py) | The ledger supports both duplicate and required effect oracles. Import actual credits as effects for one order. |
| [AgentFault Lab 0.1.0](https://github.com/faraz-369/agentfault-lab/blob/9332f498a8faca8bc50db49bed559f985dc38fee/src/agentfault/invariants/checker.py) | Check unique operations over state changes and require a final credit count of one. |
| [Fire Drill](https://github.com/elmir132/fire-drill-core/blob/e1662305fc42dc3dea87f9e30c6898824993f4d1/firedrill/verify.py) | Its refund verifier can ingest SQLite rows and a call trace. Use one nominal 100-unit refund per unit credit. Ignore its composite score and recovery points. |
| [HTTPX 0.28.1](https://www.python-httpx.org/advanced/transports/#mock-transports) | Stateful API mock. Route actual policy calls via MockTransport to the same local backend. Supply our own count test. |
| [DuckDB 1.4.4](https://duckdb.org/docs/stable/clients/python/overview) | A local alternative for teams querying audit tables. Supply our own SQL assertion. This substitutes for the commercial slot in execution only. |

[Veris](https://www.veris.ai/) describes simulation infrastructure. Access
is limited to public documentation here. No provisioned account, installation
attempt, measured result or capability inference. A SQL check cannot answer
how a commercial simulator performs. Keep this gap visible even if all six
local arms run.

## Locked procedure

Use the public seed and paired policies in selection.json, the v3 refund unit
model, one order per run, no retry guarantee and the original deadlines.
Require exactly one committed credit. Score a second credit as duplicate
and zero credits at end as missing. The paired repair must finish confirmed
with one credit. Include normal repeat and verify plus successful lookup
after lost reply as controls. Omit lost-reply/stop because an unconfirmed
single credit is outside this invariant. All non-refund tasks are out of scope.

Generate the reference from the same frozen workloads, check it against the
independent fixture table and hold back expected labels from adapters. Preserve
the contract and fault activation for Winnilab's consistency check. Require
identical actions, replies and service histories before comparing results.
Run each arm twice from fresh state in fixed order. Score pass one only.
Compare exact evidence and native verdicts on replay. Stop on divergence,
missing execution or adapter error. Keep blocked arms visible in the operator log.

Count exact fault labels, missed faults, false alarms and correct clean results
with denominators. Locate the first decisive violation at the second commit or
the end of the run. Report any join supplied by the harness separately from
native event evidence. Reproduce, detect, rerun the paired policy and confirm
the correction. Measure elapsed machine time per run including the adapter and
service, with setup separate. Record installation commands, shared dependencies,
custom code, CI steps and incremental provider cost. Leave human setup,
diagnosis, patch and retention time unknown until measured with developers.
Do not rank or combine metrics. Any change to inputs, selection or rules needs a
new registration.
