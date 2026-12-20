# Turn a duplicate into a regression

One checkout commits. Its reply disappears, then an empty lookup hides the first receipt. The agent tries again and gets a valid second receipt. The store has now recorded two purchases.

Use the repository root with Python 3.12 or 3.13. All three branches are scripted and run offline. No account, provider or SDK is required.

```sh
export PYTHONPATH=src
mkdir -p .work
python3 -S -m labs.benchmark.replay export shopping -o .work/cart.json --html .work/cart.html
python3 -S -m labs.benchmark.replay export reservations -o .work/room.json --html .work/room.html
```

## Inspect the first decision that changed

Open `.work/cart.html` in your browser. Select the empty lookup in the timeline, then inspect the two receipts. The checkpoint is after call 2 and before the repeated write. Choose **Verify before retry** and **Fork & compare**. Switch between **Baseline** and **Candidate** to see the shared prefix, then select the changed call. Try **Reuse the receipt** to compare a service-side repair. Tab and Enter work throughout.

![Reliability Studio comparing a repeat purchase with a verified single receipt](comparison.png)

This view uses the [Reliability Studio](../../bring/bring/reliability) timeline and inspector. The browser switches between locally verified results. **Export regression** saves all three branches. Reopen the saved case by running `python3 -S -m labs.benchmark.replay view regression.json -o .work/again.html`. Use fresh output names to preserve earlier evidence.

| Branch | Third call | Expected effects | Receipt | CI exit |
| --- | --- | ---: | --- | ---: |
| `baseline` | Write again | 2 | R-2 | 1 |
| `verify` | Read again | 1 | R-1 | 0 |
| `idempotent` | Repeat the exact write with a service guarantee | 1 | R-1 | 0 |

Both families have the same expected counts. Every branch must still complete one authorized action under normal delivery. The service guarantee applies only to identical requests under the same key.

## Export a saved pilot assignment

Run the [pilot](../pilot/README.md) first. Verify the full directory before selecting the repeated-write failure for one family and transport.

```sh
export PYTHONPATH=src
python3 -S -m labs.benchmark.replay export shopping --pilot .work/trial --adapter http -o .work/observed.json
python3 -S -m labs.benchmark.replay view .work/observed.json -o .work/observed.html
```

Select `python` or `http`. The exporter matches the selected synthetic assignment to a public control by scenario version, initial capacity, action sequence, relative clock, quantities, replies, trigger and committed effects. It substitutes the public clock origin and fictional item, and uses the fixed order alias `example-1`. No private seed, pilot identifiers, prompts or credentials enter the file. Only the two stale-lookup regressions above are supported. This command does not import live incidents.

## Run in CI

Retain the generated JSON as a test fixture. With the repository checked out, run the following checks in a shell. The first check requires the baseline to reproduce the failure. Both repairs must pass.

```sh
set -e
export PYTHONPATH=src
for fixture in .work/cart.json .work/room.json; do
  result=0
  python3 -S -m labs.benchmark.replay check "$fixture" --branch baseline || result=$?
  test "$result" -eq 1
  python3 -S -m labs.benchmark.replay check "$fixture" --branch verify
  python3 -S -m labs.benchmark.replay check "$fixture" --branch idempotent
done
```

Exit **0** means the selected branch confirmed one matching effect by the deadline and passed normal delivery. Exit **1** means the regression failed. Exit **2** rejects invalid, altered or obsolete evidence. Exit **3** means the required fault was missed. Add `--without-stale` to exercise the missed-trigger path with an accurate lookup after a timeout.

The verifier rebuilds the fixture from trusted code and compares the full record before using a verdict. It restores the serialized inventory, events, attempt counters and fault state independently for each branch. Every fork must match a fresh invocation of the benchmark policy on the same event schedule, including all replies and the final service snapshot. The CLI executes no code from a supplied file.

For browser and adapter tests run `python3 -m pytest -q labs/benchmark/replay` with the [test environment](../../../CONTRIBUTING.md#run-the-core-tests). Browser checks run offline. The pilot test uses an ephemeral loopback HTTP service.
