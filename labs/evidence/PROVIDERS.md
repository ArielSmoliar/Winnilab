# Bring a LangSmith or Langfuse trace into Studio

Use a sanitized local file and a separate service ledger. The two examples record the same fictional booking. Their span IDs and row order differ. Neither file can establish the number of reservations by itself.

[LangSmith runs](examples/providers/langsmith.json) · [Langfuse observations](examples/providers/langfuse.json) · [Independent service posts](examples/studio/ledger.json) · [Expected report](examples/providers/report.json) · [Debugger guide](STUDIO.md#debug-the-first-disputed-event)

## Run without an account

Install the [Evidence Lab](STUDIO.md#try-both-examples) in Python 3.12 or 3.13. These commands run from the checkout root. No provider package, API key or network connection is needed for import or replay. Choose unused output names.

```sh
d=labs/evidence/examples
for provider in langsmith langfuse; do
  trace="$d/providers/$provider.json"
  winnilab-incident import --provider "$provider" "$trace"
  winnilab-incident import --provider "$provider" "$trace" "$d/studio/ledger.json"
  winnilab-incident fork --provider "$provider" "$trace" "$d/studio/ledger.json" -o "$provider.local.json"
  winnilab-incident replay --provider "$provider" "$provider.local.json" "$trace" "$d/studio/ledger.json"
done
cmp langsmith.local.json langfuse.local.json
```

| Time | What the trace says | What the service records |
|---|---|---|
| 50 ms and 100 ms | Attempts 1 and 2 time out | The caller still lacks confirmation |
| 110 ms | Attempt 3 returns R-1 to the caller | Attempt 3 reserves two seats |
| 560 ms | The original call is still pending at the provider | Attempt 1 reserves two more seats |
| 580 ms | Attempt 1 finishes with late receipt R-2 | No new write |

The first import for each provider returns `inconclusive`. The second returns `duplicate`. The service ledger also contains another operation whose reply arrived at 110 ms. Only matching application, operation and attempt identifiers can attribute a post. With the simulated first-write-wins rule, the late acknowledgement reuses R-1. The caller still experienced the timeout.

## Prepare one authorized export

Keep the source and identifier map private. Remove customer details, free text, credentials, headers, payloads, URLs and unrelated records before import. Shift absolute times consistently to a fictional origin. Use opaque IDs across both sources. Review the fields and aggregate disclosure privately. Relative timings and amounts can still identify an incident.

Select one intended reservation or refund, one trace, the root, intermediate parents and all its relevant tool calls. Preserve the parent chain. These adapters consume **Winnilab file profiles** built from selected API fields. The `format` labels and `wl_` tags below belong to this mapping. An unmodified UI download or an arbitrary trace without correlation tags may need preparation.

### LangSmith

Use [Runs query](https://docs.langchain.com/langsmith/export-traces) to export the completed trace. Collect every page. Keep the v2 fields `id`, `trace_id`, `parent_run_ids`, `run_type`, `start_time`, `end_time` and `metadata`. Serialize the run objects in JSON mode. Place the list under `runs` with top-level `format` set to `winnilab-langsmith-runs-v2/1`. The root ID matches its trace ID. The ancestor array runs from the root to the direct parent. Tool type is `TOOL`. If your earlier [span export](https://docs.langchain.com/langsmith/run-data-format) has only `parent_run_id`, obtain the full ancestry and metadata before converting it.

### Langfuse

Use [Observations API v2](https://langfuse.com/docs/api-and-data-platform/features/public-api) with one trace ID and `fields=core,metadata`. Follow the cursor even across empty pages. Combine all `data` arrays, retain the final `meta` object without an active cursor and add top-level `format` set to `winnilab-langfuse-observations-v2/1`. Use the [wire names](https://js.reference.langfuse.com/%2F/interfaces/_langfuse_core.ObservationV2.html) `id`, `traceId`, `projectId`, `parentObservationId`, `type`, `startTime`, `endTime` and `metadata`. Tool type is `TOOL`. Include exactly one project.

### Map your instrumentation

Use flat JSON objects for metadata. Supply only fields established by the application or reviewed source material. Keep the ledger independent. Never infer an attempt ID from an amount, timestamp or the last visible receipt.

| Where | Required evidence |
|---|---|
| Root | `wl_application_id`, `wl_operation_id`, `wl_unit` (`seats` or `cents`), `wl_value`, `wl_window_ms` and `wl_attempt_count`. The root start defines zero for the ledger. Count attempts before filtering or pagination. |
| Each tool | `wl_operation_id`, unique `wl_attempt_id` and caller-side `wl_outcome` (`success` or `timeout`). The provider start is the send time. |
| Success | Supply `wl_receipt`. End time is the caller's reply. |
| Timeout | Supply `wl_timeout_ms` as a positive duration from send. If the span finishes exactly at timeout, omit the receipt. If it ends later, supply the actual late `wl_receipt`. The later end is valid only when it marks that acknowledgement. |
| Optional authority | `wl_instruction_id`, `wl_policy_id`, `wl_review_id`, `wl_approval_id`. These become local aliases. |

The adapter accepts 1–32 tool spans among 2–256 total spans. Include start and end timestamps for every span, including the root and intermediate parents. Use explicit timezone offsets and whole milliseconds relative to the root start. A span must start at or after the root start and end at or after its own start. An asynchronous child may finish after its parent. The independent service window still determines coverage. Use JSON integers for counts, durations and values. The [Studio limits](STUDIO.md#map-an-application) apply to each file. Missing or ambiguous correlation or a count mismatch withholds ledger attribution and leaves the verdict inconclusive. An unknown file version, unfinished pagination, cycle, invalid timing or unsupported outcome exits 2. Missing or conflicting late receipts stay inconclusive. The caller receipt stays empty after timeout. A separate `late_reply` on the minimized attempt carries the relative completion time and receipt alias.

A tool span ending after timeout might reflect cleanup instead of a late receipt. Exclude unsupported cases from verified claims. Neither adapter authenticates the source, the tag values or the declared coverage. Keep the reviewed files available when checking a regression.

## Optional SDK compatibility check

The normal tests use only committed fictional files. [Evidence Lab CI](../../.github/workflows/evidence.yml) runs the optional SDK checks separately on Python 3.13 after the offline fixture checks. To reproduce the separate schema check in a disposable Python 3.13 environment with the Evidence Lab installed, run the following. Package installation needs a local cache or package index.

```sh
python -m pip install langsmith==0.18.0 langfuse==5.3.0
python labs/evidence/verify_providers.py
```

This decodes and reserializes the synthetic rows through each SDK and compares the resulting operation with the reviewed report. It blocks socket and subprocess calls. It does not connect to a hosted project or certify other versions.
