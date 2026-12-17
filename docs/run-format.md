# Winnilab run formats v1 and v2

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

V1 requires `checkpoint: null`, `lineage: null` and `recordings: []`. V2 validates the checkpoint version, event cursor, clock, insertion counter, pending queue with causal IDs, component state, random stream state, recording cursor and prefix digest together. Lineage binds the parent digest, checkpoint and chosen policy. Never infer a resumable checkpoint from inspector state. V1 blocks nonempty values until a reader can validate and restore them.

## Recorded booking runs (v2)

The scenario stays v1. Passing `--recordings` to `run` creates a v2 bundle using engine 2, booking 2 and recording 1. At least four daily rates are required. A [synthetic recording](../examples/booking/recordings.json) or [reviewed local model recording](../examples/booking/recordings-real.json) supplies an ordered array of objects with source, call and response. Requests match component, operation, occurrence, request body and model settings recursively. Object key order and JSON whitespace have no significance. Arrays, text, types, missing fields and values must match exactly. A missing or changed slot stops execution with its event number and field paths. No external model API is available.

The only supported checkpoint is `before-handoff` immediately before event 6. Checkpoint schema 1 stores the completed prefix digest, clock, two pending messages, next sequence, booking state, fault setting, random stream seed and position, recording cursor and whether the planner requested a key confirmation. The current scripts make no random draws. [Validation](../src/winnilab/checkpoint.py) independently reconstructs the allowed boundary. The unchanged suffix must reproduce the parent behavior before a different policy may run.

A child stores `lineage` with `parent_digest` (integrity), `checkpoint_id` and `policy`. Events 1–5 become inherited. The selected policy first affects the handoff output. The booking service and workers run again. A child replays from its own inputs. Further forks from children are disabled. V1 remains readable and replayable without recordings.

The comparison indexes both histories by logical operation ID, expands causal references to logical IDs and compares aligned payloads in parent order. Unmatched operations are listed separately. The behavioral digest still covers full event ordering, so equal aligned fields alone do not imply equal behavior. [Try the walkthrough](tutorials/04-compare.md).

The candidate’s recorded planner uses the same v2 representation. Its single supported model profile pins the normalized call, decoded response, model revision and settings. See the [fixture review](release-notes.md). The SHA-256 in the handoff panel covers the downloaded JSON bytes, including both internal digests. Selecting a local file compares those bytes without uploading it.
