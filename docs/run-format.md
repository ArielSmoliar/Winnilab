# Winnilab run format v1

[Executable schema](../src/winnilab/bundle.py) · [Input](../examples/booking/scenario.json) · [Two-event sample](../tests/fixtures/valid.json) · [Contract tests](../tests/)

## Inputs

A scenario contains only `version` (1), `id`, `request` (id, hotel, positive limit_cents), `rates_cents` (1–10,000 positive daily quotes starting on day 1), `policy` (local or shared), `fault` (none, before or after) and nonnegative `seed`. The simulator derives the outcome. Expectations live separately in the [acceptance tests](test-plan.md). The structural sample intentionally ends early with an inconclusive result.

## History

A run contains `version` (1), a descriptive `label`, `components` (name to version string), the complete `scenario`, `initial_state`, 1–10,000 `events`, `checks` (status of pass, fail or inconclusive and a reason), the three reserved fields below and both digests. Names and identifiers are nonblank strings of up to 256 characters. Event payloads are data only.

| Event fields | Meaning |
| --- | --- |
| id, at_ms, seq | Contiguous event number starting at 1, milliseconds from midnight on day 1, unique nonnegative queue insertion counter. Sort by (at_ms, seq). |
| intent_id, logical_id, attempt | Request correlation ID, unique stable operation ID and nonnegative attempt number. Derive logical IDs from intent and operation, including day for quotes and attempt for retries. Never derive them from the event position. A correlation ID grants no worker access to a missing booking key. |
| parents | Distinct earlier event numbers that directly caused this event. A root has an empty list. |
| component, operation, input, output | Actor and action names plus two JSON objects for the call and result. |
| changes | Complete replacements of the listed top-level fields. Omitted fields stay unchanged. An explicit null clears a nullable field. |
| provenance | computed, recorded or inherited. The M1 simulator computes the events. |

The initial state has nullable text fields `watch_key`, `backup_key`, `worker` and `receipt`, a false boolean `fault_fired` and empty `rooms`. Each room has a unique id, unique key and positive price_cents. Fold changes through event N−1 for the state before N and through N for the state after. The hotel ledger and saved receipt are independent.

## Integrity and version policy

Use UTF-8 JSON, no duplicate keys, floats, non-finite values or isolated surrogates. Bound integers to ±(2^53−1), depth to 32 and files and canonical data to 16 MiB. Canonical encoding uses Python `json.dumps` with sorted keys, no ASCII escaping and separators `(",", ":")`. Digests are lowercase SHA-256 hex.

* `behavior_digest` covers the object containing initial_state, ordered events without provenance, and checks. The state transitions encode all resulting states. Labels, configuration, versions, lineage and storage details are excluded. Equal behavior does not imply equal inputs.
* `integrity_digest` covers the complete object except itself, including behavior_digest. Whitespace and key order have no effect. Anyone can recompute a checksum. Use trusted fixtures to establish origin.

Reject unknown format versions, fields outside the schema, [invalid references](../tests/fixtures/malformed.json) and [altered content](../tests/fixtures/tampered.json). A valid [different component version](../tests/fixtures/incompatible.json) permits inspection only. Use `load_bundle(path, execute=True)` before rerunning. Bump component versions when behavior changes and the format version when representation changes.

## Checkpoint boundary

V1 requires `checkpoint: null`, `lineage: null` and `recordings: []`. A future format must validate the checkpoint version, event cursor, clock, insertion counter, pending queue with causal IDs, component state, random stream state, recording cursor and prefix digest together. Lineage must bind the parent digest, checkpoint and chosen policy. Never infer a resumable checkpoint from inspector state. V1 blocks nonempty values until a reader can validate and restore them.
