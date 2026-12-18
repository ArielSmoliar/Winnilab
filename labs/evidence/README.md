# Evidence Lab

**Milestone 13** · [Open Incident Lab](https://arielsmoliar.github.io/Winnilab/demos/m13.html) · [Tutorial 17](https://arielsmoliar.github.io/Winnilab/incident.html) · [OTLP mapping guide](INCIDENT.md). Match sanitized refund attempts to service credits with `winnilab-incident`. A compatible duplicate can be opened in the earlier Evidence Lab below.

## Milestone 8 · Uncertain timing

[Investigate a refund](https://arielsmoliar.github.io/Winnilab/demos/m8.html) · [Tutorial 10](../../docs/tutorials/10-evidence.md) · [Results](../../docs/demos/m8-results.md) · [Python example](example.py)

A caller reports one receipt. The service reports two refunds and can only bound the time of the second one. Which fixes would have prevented a duplicate **for every timing consistent with these records**?

Open the [offline HTML](../../docs/demos/m8.html) in a browser. Choose **Open records** and select [caller.json](examples/caller.json) and [ledger.json](examples/ledger.json) together, in either order. Alternatively, open a single [saved investigation](../../docs/demos/m8.json). Browser calculations are local. Exported files include both input records. Use only fictional data in public issues.

## Prepare a pair

This experiment handles a single retry-first refund. Map an authorized, de-identified case into the two sample formats manually. Never supply a raw log. Use an opaque case ID, relative times and synthetic receipt aliases. Keep the original records and any mapping private. If the order is unknown, clocks cannot be aligned, or the service behaves differently, this model cannot establish what happened.

| Field | Meaning |
|---|---|
| `id` | Same case in both records. Start with a lowercase ASCII letter, followed by up to 39 lowercase letters, digits or hyphens. |
| `amount_cents` | Requested amount and each observed credit in integer cents. |
| `timeout_ms`, `returned_ms`, `receipt` | From the caller, measured from first send. Record the receipt the caller actually received. |
| `retry.at_ms` | When the retry posted, relative to the same origin. The modeled retry takes exactly 10 ms after timeout. |
| `original.earliest_ms`, `original.latest_ms` | Inclusive bounds for the original posting. Use the tightest supported interval. Limit 1,001 integer points. |
| `retry.receipt`, `original.receipt` | Map distinct observed receipts in posting order to `R-1`, `R-2`, etc. Reuse the same aliases in both records. |

Each file must be UTF-8 JSON, at most 64 KiB, with the exact sample fields and no duplicate keys. Numeric inputs are plain integers from 1 to 1,000,000. Timeout must exceed 10 ms and precede the deadline. Receipt aliases range from R-1 to R-9999. Incompatible but well-formed observations yield **Inconclusive** with conflicting field names. A partially overlapping window excludes any time at or before the retry. Keep both bounds unchanged when comparing fixes. Editing them creates a different scenario.

## Check a policy

Install from the repository root with Python 3.12 or 3.13 in a fresh virtual environment.

```sh
python -m pip install . ./labs/regression ./labs/evidence
winnilab-evidence analyze labs/evidence/examples/caller.json labs/evidence/examples/ledger.json -o evidence.local.json
winnilab-evidence verify evidence.local.json
winnilab-evidence check evidence.local.json --deadline-ms 431
python labs/evidence/example.py
```

`analyze` defaults to a 150 ms key lifetime and a deadline of 400 ms or one millisecond after timeout, whichever is later. The browser uses the same defaults for a new pair. A saved handoff includes version 1, both observations, policy settings and the computed report. It carries no executable code. `verify` recalculates the complete report and compares fields and types. This establishes internal consistency only. It cannot authenticate a source or detect a coherently altered pair.

`check` verifies the handoff before applying optional overrides. Choose `--handler original`, `shared` or `reconcile` (default). Exit 0 means the selected policy passed every compatible timing, 1 means at least one counterexample, and 2 indicates an error or inconclusive evidence. Analysis and verification can succeed on a reproducible failing policy. Output paths must be new. Keep private files outside your checkout.

## How it works

The original handler retries with a different key. For each feasible arrival the Python implementation first reproduces the caller and both ledger rows with the [M7 virtual service](../regression). It then runs Shared and Reconcile on the same input. Shared retries with the same key immediately. Reconcile waits until its deadline, looks up the durable refund and retries with the same key only on a miss. A key expires before an arrival at the same instant. Final success requires one credit for the right amount and a matching receipt actually received by the caller.

The browser calculates the same outcomes directly. With very short lifetimes, two distinct failure intervals can appear because either request can arrive first after the lookup. Counts carry no probability weights. This model assumes instantaneous, complete lookup, a fixed retry flight and no other writers. It excludes additional retries, clock drift and eventual consistency. A policy can pass this window and still fail elsewhere.

To test application code, adapt [example.py](example.py). Inject the local service into a trusted synchronous function and call `evaluate(caller, ledger, settings, handler)`. Keep the unchanged failing control and the normal-delivery checks. Run only trusted code disconnected from external services. The callable runs in your Python process.

## Independent exercise

Give a second engineer the normalized pair and settings without the expected outcome. Have them generate a fresh handoff, identify the first failing timing, extract that replay, test a fix and verify the first engineer’s export. Record elapsed time, mismatches and any assumptions the model could not express privately. Share only a fictional reproduction [in a field report](https://github.com/ArielSmoliar/Winnilab/issues/new?template=field-test.yml). No external trial has been completed.

Run `python labs/evidence/verify_demo.py` to check the generated examples. Pass `--write` after changing the UI or synthetic fixtures. The [CI workflow](../../.github/workflows/evidence.yml) runs the Python, independent interval and offline browser checks.
