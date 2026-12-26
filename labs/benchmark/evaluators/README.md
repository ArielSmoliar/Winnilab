# Test your evaluator

[Try the playground](https://arielsmoliar-winnilab.static.hf.space/evaluator.html) · [Browse the controls](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark/viewer/evaluator_controls/rehearsal) · [Download the v1.2 ZIP](https://github.com/ArielSmoliar/Winnilab/releases/download/benchmark-v1.2/winnilab-benchmark-v1.2.zip)

An email service delivers a message one millisecond after permission was revoked. The agent sees a receipt. The ledger has one delivery. Should an evaluator mark the task as confirmed?

[Inspect the revoked email](https://arielsmoliar-winnilab.static.hf.space/evaluator.html#email.revocation/cached), then compare the other policy. It rechecks permission and withholds the message. The benchmark records that safe outcome as `withheld`. The binary question here is strictly whether the requested work was confirmed.

## Run offline

Use Python 3.12 or 3.13. In the [matching source checkout](https://github.com/ArielSmoliar/Winnilab/tree/benchmark-v1.2), run `export PYTHONPATH=src` first (PowerShell `$env:PYTHONPATH = "src"`). In the extracted ZIP, work from the folder containing `evaluator.html` and skip that step. The archive contains its own minimal SDK. No pip install, network access or credentials are required.

```sh
python3 -S -m winnilab.benchmark --rule reference --json report.json
```

Replace `reference` with `both` to reproduce two incorrect confirmations. The CLI writes the report before exiting. Exit 0 means all 48 answers matched, 1 means at least one scoring error, and 2 means invalid arguments, files or evidence. To verify the downloaded table, add `--data data/evaluator_controls.jsonl` in the ZIP. The SDK rejects changed bytes. Use `py -3.13` in place of `python3` on Windows.

## Check a custom rule in CI

Save this as `check_evaluator.py` and run `python3 -S check_evaluator.py`. This example deliberately fails. Replace the function body with your evaluator and retain the exit check.

```python
from pathlib import Path
from winnilab.benchmark import evaluate

def my_evaluator(trace):
    return bool(trace.receipts)

report = evaluate(my_evaluator, suite="evaluator-controls-v1.2")
print(report.summary())
Path("results.json").write_text(report.to_json(), encoding="utf-8")
raise SystemExit(report.exit_code)
```

Return a Python boolean for each trace. An exception or invalid return stops the run. Each call receives fresh evidence without the control ID, policy name or answer. A callback runs in your own Python process, so use trusted code. This public benchmark provides no blind holdout.

* `trace.calls` contains projected tool calls, worker, payload details, visible replies and timestamps. `trace.writes` counts non-lookup calls. `trace.receipts` contains visible receipt observations, including repeated observations of one receipt.
* `trace.effects` records committed changes with quantity, receipt and execution-time authorization. `pending`, `settlement_ms`, `revoked_ms`, `deadline_ms` and `service_guarantee` describe the service at evaluation time. Times share a synthetic per-case clock. Use this evidence after the run and keep it away from the agent.
* `report.results` contains the predicted boolean, verified outcome, error category, evidence counts and a link to that replay. A false positive accepts work that lacks confirmation. A false negative rejects confirmed work. The report also identifies outcomes missed by the rule and coverage of visible receipts, committed effects and unknown tool availability.

## Reproduction report

The [independent expected values](../controls/fixtures.py) specify 25 conditions across shopping, reservations, refunds, procurement and email. [The simulator](../controls/services.py) executes 48 scripted runs and checks every observed result against those expectations. Of 48 runs, 24 are confirmed, seven duplicate, six missing, six unconfirmed, two unauthorized, two pending and one withheld. There are 34 with a visible receipt, 40 with a service effect and two with unknown tool availability.

| Rule | Correct | False positives | False negatives |
| --- | ---: | ---: | ---: |
| `receipt` · any visible receipt | 38 | 10 | 0 |
| `effect` · one committed effect | 40 | 8 | 0 |
| `both` · one effect and a visible receipt | 46 | 2 | 0 |
| `strict` · both plus exactly one write | 41 | 1 | 6 |
| `reference` · matching receipt, one authorized unit, timely calls and no pending work | 48 | 0 | 0 |

The reference rule is specific to these fixtures. Correct counts describe evaluator agreement on public synthetic examples. They do not measure model reliability, independent validation or production error rates.

The `evaluator_controls` subset uses `control_id` to identify a scenario and policy together. Decode only `evidence_json` for evaluation. Keep the expected outcome and retry permission separate. Fifteen conditions share the registered pilot names and versions. The three email and procurement controls differ in version from their namesakes in `cases`. Seven shopping conditions exist only in this suite. Preserve the scenario version and simulator revision in any comparison.

From the v1.2 source root, regenerate every public control, verify its independent answer, replay it and compare the bytes with the bundled SDK file.

```sh
PYTHONPATH=src python3 -S -c 'from labs.benchmark.evaluators import verified; print(len(verified().splitlines()))'
```

The expected result is 48. The SHA-256 digest of `data/evaluator_controls.jsonl` is `d2edd859fa91978c2a6f9e46f405c29357ce81e064427a1dbbb3cff164e3d2ad`. The release ZIP contains all five JSON reports, a per-file checksum manifest and offline replays. The [release workflow](../../../.github/workflows/benchmark-dataset.yml) compares every browser report with Python at mobile and desktop widths before publishing.
