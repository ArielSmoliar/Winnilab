# Reconstruct one refund from an OpenTelemetry trace

Did the first request still post a refund after the caller timed out? A successful retry tells you what the caller saw. Match its trace to independently recorded service credits to find out what posted.

[Open the inspector](https://arielsmoliar.github.io/Winnilab/demos/m13.html) · [Sample trace](examples/incident/trace.json) · [Sample ledger](examples/incident/ledger.json)

For multiple operations, authority links or a Studio export of this refund, see [Import a local incident for Studio](STUDIO.md).

## Try the fictional case

From a Winnilab checkout in a Python 3.12 or 3.13 virtual environment, run the following commands.

```sh
python -m pip install . ./labs/regression ./labs/evidence
CASE=labs/evidence/examples/incident
winnilab-incident analyze "$CASE/trace.json" "$CASE/ledger.json" -o incident.local.json
winnilab-incident verify incident.local.json "$CASE/trace.json" "$CASE/ledger.json"
```

The caller times out at 100 ms. Its retry returns a receipt at 110 ms. The first attempt posts at 560 ms. Two separate $48 credits leave $96 on the service ledger. The report calls the earlier credit R-1 and the later credit R-2.

```sh
winnilab-incident check "$CASE/trace.json" "$CASE/ledger.json"
winnilab-incident check "$CASE/trace.json"
```

The first check exits 1 for a duplicate. The second exits 3 because the service evidence is missing. In CI, evaluate these separately so the expected duplicate does not stop the exercise. Use a new filename for every export.

## Prepare your evidence

Use only local records you are authorized to analyze. Remove identifiers, payloads, personal data, secrets and unrelated context **before** import. Substitute consistent opaque IDs across both sources. Keep the mapping private. Work outside your checkout with any sensitive material. Review minimized reports before sharing them, since exact amounts and relative timings may still identify a transaction.

1. Select one logical refund, including the original timeout and its successful retry. Preserve attempts' span IDs and trace ID consistently when de-identifying the ledger.
2. Identify the actual service credits for that operation. Establish the shared clock origin and record each commit in milliseconds from the first send. Do not infer identities by amount, timestamp or array position.
3. Mark the ledger complete only if its coverage includes late credits for both attempts and excludes unrelated operations. Leave it partial when coverage is uncertain.

### Trace fields

Use a JSON object with the [OTLP JSON encoding](https://opentelemetry.io/docs/specs/otlp/#json-protobuf-encoding) and the `resourceSpans[].scopeSpans[].spans[]` hierarchy. This importer implements a bounded two-attempt profile. Each client span uses nonzero hex `traceId` (32 characters) and `spanId` (16). Letter case is ignored for hex IDs. If present, `kind` must be 3. A reported `status.code` of 1 contradicts the timeout and 2 contradicts the successful reply. Unset or absent status is allowed.

The two spans each need a positive duration. Use unsigned decimal nanoseconds in `startTimeUnixNano` and `endTimeUnixNano`. Decimal strings preserve precision across JSON readers. The Python importer also accepts JSON integers. Relative times must fall on whole milliseconds from the original send. Do not round away uncertainty to make records fit.

Each span's `attributes` array contains `key` and `value` pairs. These Winnilab keys describe your mapping into the incident model.

| Attribute | OTLP value field | Meaning |
|---|---|---|
| `winnilab.operation_id` | `stringValue` | One opaque refund ID shared across attempts and ledger |
| `winnilab.attempt` | `intValue` | 1 for the original and 2 for the retry |
| `winnilab.amount_cents` | `intValue` | Requested amount in whole cents |
| `winnilab.outcome` | `stringValue` | `timeout` for the original and `success` for the retry |
| `winnilab.receipt` | `stringValue` | Receipt observed on the retry only |

Use decimal strings or JSON integers for `intValue`. The importer recognizes exactly two spans tagged with these fields. Other spans still count toward the size limit and cannot reuse a tagged span's ID in that trace. Resource metadata, names, other attributes, events and free text stay out of the report.

### Service fields

The ledger is a separate JSON object. The top level contains `operation_id`, `trace_id`, `complete` (boolean, defaults to false) and `commits` (array). Each entry describes one durable credit.

| Field | Meaning |
|---|---|
| `span_id` | The full hex ID of the originating client attempt |
| `receipt` | An opaque ID for a posted credit, unique within the ledger |
| `amount_cents` | Posted amount as a JSON integer |
| `at_ms` | Relative posting time as a JSON integer |

All amounts must be 1–1,000,000 cents and all relative times 0–1,000,000 ms. Operation IDs and receipt labels are case sensitive, printable and up to 256 characters. Each UTF-8 file is limited to 1 MiB, with at most 32 nesting levels, 256 spans and 32 credits. Invalid structure, duplicate JSON keys, duplicate mapped attributes, nonfinite numbers and out-of-range values are rejected.

## Interpret the result

| `check` exit | Result | Evidence |
|---|---|---|
| 0 | Single | A complete ledger shows one credit matching the successful retry |
| 1 | Duplicate | A complete ledger shows one matching credit per attempt, with distinct receipts |
| 2 | Invalid | Input cannot be parsed or represented within this profile |
| 3 | Inconclusive | Required links or receipts are missing, coverage is uncertain or records disagree |

A retry credit must fall between the retry's send and response. The original can post before or after its timeout. Missing, ambiguous or contradictory evidence generates fixed descriptions. An unlinked credit has a null attempt. A missing receipt stays null. The report assigns local receipt aliases in posting order, with attempt number breaking ties. A caller-only alias shows what the caller observed even when the ledger is absent.

`analyze` writes a minimized report with relative timings, integer amounts, attempt numbers, outcomes, receipt aliases, coverage, issues and verdict. It exits successfully for a well-formed inconclusive case. `verify` recomputes against the original inputs and compares the minimized result. It cannot authenticate a source, detect changes to discarded fields or prove a claim of completeness.

## Replay the supported timing model

```sh
winnilab-incident handoff "$CASE/trace.json" "$CASE/ledger.json" -o evidence.local.json
winnilab-evidence verify evidence.local.json
```

The [Evidence Lab](README.md) handoff assumes a timeout above 10 ms, an immediate 10 ms retry posting at return and a later original credit. The sample reproduces one exact arrival at 560 ms. Alternative handlers are simulation results under those assumptions. Other valid incident reports may be ineligible for this handoff.

## Generate fresh SDK spans offline

The optional [SDK example](otel_example.py) starts an in-memory tracer, emits a parent and two refund attempts on a synthetic clock and encodes the spans using OpenTelemetry’s protobuf exporter. It follows the [OTLP JSON encoding rules](https://opentelemetry.io/docs/specs/otlp/#json-protobuf-encoding) for numeric enums and hexadecimal IDs. New span IDs change on each run. The minimized report must still match the published fixture.

```sh
python -m pip install opentelemetry-sdk==1.38.0 opentelemetry-exporter-otlp-proto-common==1.38.0
python labs/evidence/otel_example.py
```

No telemetry collector or provider account is needed. The fictional service ledger is constructed separately with the originating span IDs. The SDK packages are optional and the importer itself needs neither.
