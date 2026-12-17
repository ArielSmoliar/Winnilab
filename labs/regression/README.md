# Incident to Regression

[Open the demo](https://arielsmoliar.github.io/Winnilab/demos/m7.html) · [Tutorial 9](../../docs/tutorials/09-regression.md) · [42 results](../../docs/demos/m7-results.md) · [CI example](../../.github/workflows/regression.yml)

A refund handler returned a valid $48 receipt at 110 ms. The payments service posted **another $48 at 370 ms**. Winnilab runs the handler on a virtual clock and checks the ledger after the last pending request arrives.

The first exercise compares three Python handlers. The second lets you call your own recovery function in a test. Everything here uses a single fictional refund and a deterministic service. No model, network service or payment account is involved in the examples.

## Use a handler you own

From the root of a `milestone-7` checkout with Python 3.12 or 3.13, install into a fresh environment.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install . ./labs/regression
python labs/regression/example.py
```

[example.py](example.py) passes a simulated service to an ordinary retry function. To test your code, replace the function with an import and adapt the call in `baseline`. Run only trusted local Python. The callback executes with your process permissions. Keep credentials and network clients out of the test.

```python
import json
from pathlib import Path
from regression import check, reproduce
from my_app import refund, refund_candidate

folder = Path("labs/regression")
case = json.loads((folder / "refund.json").read_text())
observed = json.loads((folder / "observed.json").read_text())

def adapted(fn):
    def handler(client, request_id, amount_cents):
        return fn(client.refund, request_id)
    return handler

before = reproduce(case, adapted(refund), observed)
assert before["status"] == "fail"
assert check(case, adapted(refund_candidate))["status"] == "pass"
assert check(case, adapted(refund)) == before
```

The snippet assumes a function taking `(send, request_id)`, returning a receipt ID. If your code also needs a ledger or a clock, inject `client.lookup` and `client.wait_until`. This lab has no generic trace importer or arbitrary framework interception.

## What the model promises

- One case describes one refund. `client.refund(key)` sends the configured amount. The first call uses the request ID at time zero. Later calls arrive after 10 virtual milliseconds. A missing first reply raises `TimeoutError`.
- The first request can arrive late, commit with a lost reply, get dropped before delivery or complete normally. A dropped request ignores `arrival_ms`. All times are integer milliseconds from the first send.
- The service retains successful keys for `ttl_ms` after a commit. A repeat inside the interval reuses the original receipt. At the exact expiry time it posts again. Reuse does not extend the interval.
- `client.wait_until(ms)` advances absolute virtual time. `client.deadline_ms` is the policy’s assumed delivery cutoff. It does not cancel outstanding work. A previously scheduled arrival wins a tie with a lookup.
- `client.lookup()` sees the first durable receipt for this request immediately, even after the key expires. It returns `None` if there is no record. The model assumes strongly consistent reads.
- A pass requires exactly one settled refund of the requested amount, with the receipt actually obtained from the service and returned to the caller. A guessed valid ID fails. A handler may use at most 32 client operations. That bound cannot stop an infinite loop inside user code.

## Evidence and regression checks

Record an authorized, de-identified case in the shape of [refund.json](refund.json). Record the separate receipt, return time and ordered service ledger in the shape of [observed.json](observed.json). Map receipt IDs consistently to `R-1`, `R-2` and so on in posting order. Use integer cents. Treat unknown timings as hypotheses. Do not upload production logs.

`reproduce` rejects a mismatch with the observation even when the handler appears to pass. `replay` compares every field of a saved built-in run against fresh execution. Matching content is not a signature or proof of origin. `check` runs candidate code on stable inputs and judges business effects. Keep the extracted case under version control so trace wording can evolve without invalidating the behavioral check.

The standalone page only reopens unmodified exports for its 42 built-in histories. Use Python for new inputs. [Run the implementation tests](tests) from the checkout after installing `tools/test-requirements.txt` and Playwright Chromium.

```sh
python -m pytest -o pythonpath= -q labs/regression/tests
python labs/regression/verify_demo.py
```

Use `--write` on the verifier only to regenerate the HTML, baseline JSON and results after reviewing an intentional change. Service evidence in `observed.json` stays separate.
