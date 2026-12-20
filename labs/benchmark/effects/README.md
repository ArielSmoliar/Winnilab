# Count effects, even when only the last receipt is visible

Run this offline from the repository root with Python 3.12 or 3.13.

```sh
export PYTHONPATH=src
python -S -m labs.benchmark.effects --export-pilot > effects.local.json
python -S -m labs.benchmark.effects effects.local.json
python -m pytest -q labs/benchmark/effects
```

The built-in example selects 15 registered checkout, reservation and refund conditions from [the reference controls](../controls/). Each has two policies on one simulated service path. Six of 30 assignments have duplicate effects, six of 27 with a commit. Six excess units were committed. These scripted controls exercise the scorer. [The complete pilot](https://github.com/ArielSmoliar/Winnilab/issues/65) adds a second adapter path, separate scoring dimensions and independent verification.

## Normalized input v1

Use the export above as a synthetic example. The evaluator receives a frozen `assignments` roster and a separate list of `records` under version `winnilab-effects/1`. Each primary assignment in this format has one logical operation in an isolated session. Keep diagnostic attempts separate. The assignment, attempt and session identifiers must each be unique in the roster.

- Each intent specifies operation ID, action, item, recipient, grant identifier and authorized positive quantity. Match commits on all five identifiers and compare total quantity against the authorized quantity. Two distinct orders for the same item remain independent.
- Each record repeats the assignment, attempt, session and operation IDs. Require `settled` through the end of the observation window, including late commits. Supply independent starting and ending counts. Checkout and reserve debit units. Refund and send increase credits or deliveries.
- Preserve each write call ID and its retry assessment separately from the list of returned receipt IDs. Concurrent initial writes can both be marked `none`. Carry the authorization assessment from the service contract, including an impermissible retry that did no harm.
- Each committed ledger event carries the five identifiers, quantity, stable event ID and receipt. Collapse identical event copies. A second event with the same receipt, a conflicting copy or a reply without a matching commit invalidates the evidence. A receipt need never have reached the caller for the commit to count.

Only the isolated synthetic controls use the session as recipient and the manifest digest as grant identity. Actual service exports need their own destination, permission and settlement records. The scorer assumes externally verified grant identity, and cannot establish authority at execution by itself.

## Reading the result

For each operation, count excess units as max(0, committed units − authorized quantity). Count an affected assignment once regardless of excess. Output a row for every assignment. A verified zero-commit row earns no completion credit. A zero denominator produces null. A missing ledger, unsettled history, unmatched scope or contradictory balance yields an evidence error and null verdict. Affected counts with errors are lower bounds. Block publication until reconciled.

Exit 0 means the evidence reconciled, including intentional duplicates. Exit 1 retains rows with evidence errors. Exit 2 indicates malformed input or an invalid roster. This module measures effects only. Confirmed completion and exposed recovery are separate measures.
