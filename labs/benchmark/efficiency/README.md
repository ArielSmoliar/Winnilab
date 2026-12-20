# What did a confirmed outcome cost?

Run these commands from the repository root with Python 3.12 or 3.13. The [example](example.json) uses fictional USD prices.

```sh
export PYTHONPATH=src
python3 -S -m labs.benchmark.efficiency labs/benchmark/efficiency/example.json
python3 -m pytest -q labs/benchmark/efficiency
```

To measure the [scripted pilot](../pilot/README.md), run `python3 -S -m labs.benchmark.efficiency .work/trial` on its directory. The runner measures elapsed microseconds with a monotonic clock around each dispatch, including adapter setup and teardown. It stores these observations separately in `.elapsed` files so they cannot change deterministic replay. Older runs have unknown wall time. The simulated clock runs from task time zero to the last tool response. Evaluator settlement is excluded. Tool discovery is separate from service invocations. Scripted decisions have zero model calls, tokens and cost.

The reader verifies completed pilot results against local replay. An interrupted attempt stays in the cohort. Missing telemetry remains unknown. Diagnostic charges declared through the pilot journal are estimates, separate from primary costs. Timing sidecars are local observations with checked assignment identity. They cannot be reconstructed from the deterministic replay.

## Usage record

Use `winnilab-usage/1` with one prompt group and one source type per file. Keep scripted, replay and provider runs separate. Only synthetic records are included here. Never include prompts or credentials.

- `assignments` is the frozen roster. Each row gives an assignment ID, primary attempt ID, family, configuration, condition and independent outcome. Only `confirmed` counts. Use null for a missing verdict. Set `retry_eligible` only after independently verifying a first provider failure with no answer, tool calls or effects.
- `attempts` contains unique attempt IDs joined by assignment ID. A primary has a null `original_attempt_id`. At most one diagnostic can link to a qualified original. A tool retry within a primary adds calls to the same attempt.
- Provide nonnegative integer `wall_us`, `simulated_ms`, `service_calls`, `model_turns` and `tokens` (total exposed input and output tokens), or null per unavailable measure.
- Use `currency` USD and integer `cost_usd_micros` (one dollar is 1,000,000). Record `pricing_revision` and `basis` as measured for observed charges or estimated for documented rates. Use the applicable price revision, including cache or tool charges, at dispatch. For unpriced apps use null cost and unknown basis. A known charge can coexist with missing token usage. No automatic currency conversion or live billing occurs.

## Worked reconciliation

Four attempts at an illustrative $0.50 each produce two confirmations. One task misses its goal and another times out. Primary spend is $2.00, or $0.50 per assignment and $1.00 per confirmation. One $0.25 diagnostic raises total spend to $2.25. Neither primary ratio changes.

The report includes observed counts, missing counts, known sums, totals and nearest-rank p50 and p95 for each metric overall and by family, configuration and condition. Distributions use observed values. Incomplete price coverage suppresses total cost and both unit costs. Zero confirmations or unknown verdicts suppress cost per confirmation. Check denominators before comparing groups.
