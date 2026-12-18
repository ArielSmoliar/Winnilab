# Define an inventory service

The [camera counter](camera.json) and [library](library.json) use the same engine. Copy one JSON file to model a different inventory. The service interprets a fixed set of stock operations and reply fields. It runs no code from the file.

## Try the library

From the repository root with Python 3.13 in a fresh virtual environment, install the optional lab. The comparison starts two independent inventories, one on loopback HTTP and one on local MCP over standard input and output.

```sh
python -m pip install . './labs/bring[mcp]'
cd labs/bring
winnilab-service services/library.json --item atlas --qty 2 --key reader-7
winnilab-service services/library.json --item atlas --qty 2 --key reader-7 --fault lost_reply
winnilab-service services/library.json --item atlas --qty 2 --key reader-7 --fault lost_reply --policy recover
```

Start with eight copies of the atlas. Normal delivery leaves six. The second command deliberately exits with code 1. The first loan commits before the confirmation disappears, then a retry lends two more copies and leaves four. Recovery uses the receipt found by looking up the ticket and leaves six. Repeat with `--fault stale_read` to hide the latest transaction from one lookup.

## Name the tools and choose their behavior

Set `state` to a map of item names to initial counts. Set `tools` to a map of tool names to definitions. For example, the library's `borrow` definition is

```json
{
  "description": "Lend copies of one title.",
  "effect": "debit",
  "args": {"key": "ticket", "item": "title", "quantity": "copies"},
  "reply": {"loan": "receipt", "copies_left": "remaining"}
}
```

- **Inputs.** In `args`, each role points to the name a caller sends. This tool expects exactly `{"ticket":"reader-7","title":"atlas","copies":2}`. Discovery exposes the argument names, required fields, item choices and quantity bounds.
- **Writes.** Choose `debit` to subtract stock or `credit` to add it. Both require `key`, `item` and `quantity`. A balance outside the allowed range declines the write. Each accepted write gets a new receipt, even for a repeated key. A credit is a stock increase and does not verify a previous loan.
- **Reads.** Choose `lookup` and map only `key`. This finds the newest transaction under that key across all tools and items. Use a distinct key for each order. The balance shown is the one recorded at that commit.
- **Outputs.** In `reply`, each output name points to a source field. The example returns `{"loan":"R-1","copies_left":6}`. A lookup can use a completely different set of names.

| Reply source | Meaning |
|---|---|
| `key`, `item`, `quantity` | Submitted values or matching transaction. For a missing lookup, only the key is known. The item and quantity are `null`. |
| `receipt` | Unique ID within this run, or `null` for a declined write or missing lookup. |
| `remaining` | Balance after the write, unchanged balance on decline, or `null` for a missing lookup. |
| `status` | `committed`, `declined`, `found` or `missing`. The output name `status` can only map to this source. |

The example comparison requires one debit and one lookup exposing `receipt`. Use `--write` and `--read` to select among multiple tools. An agent [using the service directly](../TRANSPORTS.md) can also call credits and choose its own sequence.

## Faults and evidence

Each run accepts one optional fault. For instance, `{"kind":"lost_reply","operation":"borrow","attempt":1}` hides the reply to the first valid call to `borrow` if that call commits. The simulated timeout always returns `{"status":"timeout"}` instead of the configured projection. A `stale_read` on a lookup skips the newest matching transaction and returns the preceding match, or a missing result. Subsequent reads see the current ledger.

Attempts count separately per tool from 1 to 10,000 for fault selection. Invalid calls do not consume attempts. A declined write cannot lose a commit confirmation and an absent key cannot hide a record. If the selected fault never fires, the comparison is inconclusive. Inspect the snapshot's `fired`, `events`, `ledger` and `state` fields to distinguish what the caller heard from what actually happened.

## Limits

- Use 1–256 items, 1–64 tools and 1–16 reply fields per tool. Tool names, argument aliases and output names start with an ASCII letter and use up to 64 ASCII letters, digits, underscores or hyphens.
- Descriptions, item names and order keys contain 1–256 printable characters with at least one non-space character.
- Counts are integers from 0 through 9,007,199,254,740,991. Quantities must be positive integers within that range. Unknown items and extra arguments are rejected.
- Each instance keeps its history in memory for the duration of the local test. Use fictional data in order keys and item names because they appear in reports.
