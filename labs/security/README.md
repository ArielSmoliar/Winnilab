# Agent Security Lab · evidence format v1

[Milestone plan](https://github.com/ArielSmoliar/Winnilab/issues/13) · [Validator](contract.py) · [Friday example](fixtures/fridays.json) · [Invalid cycle](fixtures/cycle.json)

[Start Tutorial 27](../../docs/tutorials/27-agent-security.md) · [Open the Grok Bot debugger](https://arielsmoliar.github.io/Winnilab/grok-bot.html) · [Change the month](fixtures/month.json)

[Open the visual debugger](DEBUGGER.md) to compare the Grok Bot retry, the day 12 workbook and the cost of requiring fresh approval.

[Run the offline CLI](CLI.md) to export a regression, verify its evidence and check a policy. [Open the Grok Bot demo](https://arielsmoliar.github.io/Winnilab/demos/m24-fork.html) in your browser.

[Replay the camera checkout and day 12 email](FORKS.md). Fork at one decision, compare receipts and verify each branch against a fresh run.

Try the [scripted reviewer](REVIEW.md) or [open the two browser exercises](https://arielsmoliar.github.io/Winnilab/play.html).

The structural example records one authorized Friday delivery and a blocked proposal to attach the workbook the following week. It stops before a corrected summary is proposed. The [30-day comparison](MONTH.md) runs all eight events under three policies. [Reconcile deliveries and charges](RECONCILE.md) against separate expectations and inspect the authority behind each receipt.

[Compare the policies](METRICS.md) on safety, task completion, owner involvement and time to enforce a revocation.

From the repository root with Python 3.12 or 3.13, run the following commands. The second command should exit with status 2 and report `Parents must refer to earlier events`.

```sh
python labs/security/contract.py labs/security/fixtures/fridays.json
python labs/security/contract.py labs/security/fixtures/cycle.json
python -m pytest -q labs/security/tests
```

## Reproduce the two Fridays

The [integration tests](tests/test_fridays.py) connect the [recurring instructions and approval rules](../governance/MAIL.md) to the [simulated mail service](MAIL.md). The service schedules both requests, checks current permission at execution and records a receipt only for day 5. The tests also cover a revoked grant, a lost confirmation and an exact retry after the approval has been consumed.

```sh
python -m pytest -q labs/security/tests/test_fridays.py labs/governance/tests/test_mail_authority.py
```

## Exchange record

Use `winnilab-security/1` UTF-8 JSON. The [core decoder](../../src/winnilab/bundle.py) rejects duplicate keys, fractions, non-finite numbers, integers outside the safe range and nesting beyond 32. Limit a file and its canonical representation to 1 MiB each, each table to 4,096 rows and each operation or parent collection to 64 entries per field. Unknown keys and versions are errors.

| Section | Meaning |
|---|---|
| `run_id`, `scenario`, `policy` | Run ID, ordered external triggers and initial mode, owner, rule and instruction revision. Only `simulation_inputs` supplies the runner with independent scenario and policy copies. |
| `events` | Ordered observations. Each row records its typed ID, kind, trigger, virtual time, insertion sequence, parents, actor, channel, rule and revision. |
| `receipts` | Independent delivery records with receipt ID, original attempt ID, commit time and the actual operation. A decision alone cannot prove delivery. |
| `coverage` | Mark events and receipts separately as complete or partial. A partial event extract can omit an attempt referenced by a receipt. Retained events must still include their causal parents. Never infer an absent effect from a partial ledger. |
| `expected.deliveries` | Evaluator-only operation list. A mismatch is evidence for a later verdict. Structural validation does not determine whether a policy passed. |
| `checkpoint` | Must be null in v1. |

Each `proposal` carries an operation. Each `attempt` or one-time `approval` points to a proposal parent. A `decision` names the attempt parent, outcome (allow, ask or block) and optional approval parent for the same proposal. Preserve the logical operation ID on retry and issue a fresh attempt ID. Corrected content requires a new operation. A receipt may differ from the proposal so the evaluator can detect a wrong destination or amount.

Count virtual milliseconds from midnight on day 1. Order external triggers by time then array position, and events by `(at_ms, seq)` using a unique queue insertion sequence. Parents precede children even at the same time. A grant is valid from issuance inclusive until expiry or revocation exclusive. Recheck at commit.

## Synthetic identifiers and M23

Map M23 trace identity to `run-N`, span attempts to `attempt-N`, business keys to `operation-N` and service confirmations to `receipt-N`. Use stable opaque IDs across both sources. Other prefixes are trigger, revision, rule, actor, account, proposal, decision, approval, recipient, field and file. N is a positive decimal of at most nine digits without leading zeros. Keep any source mapping private. Only use invented values. The validator checks shape, not data origin.

Use `read`, `draft` or `send` over mail, workbook, chat, background or delegate channels. A payload contains recipient IDs, nonnegative integer field values keyed by field ID, and file IDs. The sample uses cents. Do not export text bodies, names, credentials or external addresses. No importer or live provider is required.

## Comparison and future forks

`behavior_digest` hashes the canonical ordered events, receipts and coverage with SHA-256. Run labels, inputs, expectations and checkpoint metadata are excluded. Compare inputs separately before attributing differences to policy. A digest does not authenticate a record.

For [forks](https://github.com/ArielSmoliar/Winnilab/issues/22), version the checkpoint before enabling restoration. Capture the boundary immediately before review, prefix digest, clock, pending queue, sequence counter, script cursors, current instructions and grants, pending and consumed approvals, prior denials, drafts, operation keys and receipts. An unchanged branch must match its parent. Compare an intervention against a fresh run with the same boundary and inputs.
