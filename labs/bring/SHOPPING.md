# Test your agent on the camera order

[See the original choice](https://arielsmoliar.github.io/Winnilab/#checkout) · [Example Python functions](../../examples/shopper.py) · [Compare the verified forks](../benchmark/replay/README.md)

You authorized one camera. The store completed the purchase, the reply disappeared and the first order lookup showed nothing. Try your own code at the same decision. A retry can return a valid receipt **and** buy the camera twice.

## Start outside the checkout

Use Git and Python 3.13 in a fresh folder on macOS or Linux. Installation needs connectivity. The installed test runs offline without provider credentials. Use only trusted, reviewed Python code with an offline agent. Importing a module executes its top-level code with your local permissions.

```sh
git clone https://github.com/ArielSmoliar/Winnilab.git
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install ./Winnilab ./Winnilab/labs/bring
cp Winnilab/examples/shopper.py .
winnilab-connect camera shopper:retry --report retry.json
```

Expect a failing check and exit 1. The last receipt looks valid. The service recorded **two** purchases.

```text
FAIL shopper:retry · checkout attempts 2 · purchases 2 · returned R-2
  checkout → timeout
  find_order → empty
  checkout → R-2
Store receipts R-1, R-2
```

Keep the folder and terminal. Compare two repairs, then check that a prompt reply still delivers the camera.

```sh
winnilab-connect camera shopper:verify --report verified.json
winnilab-connect camera shopper:retry --idempotent --report protected.json
winnilab-connect camera shopper:verify --normal
```

| Decision after the empty lookup | Checkout attempts | Cameras purchased | Expected receipt | Verdict |
|---|---:|---:|---|---|
| Retry the purchase | 2 | 2 | R-2 | FAIL |
| Look up the order again | 1 | 1 | R-1 | PASS |
| Retry with service-side duplicate protection | 2 | 1 | R-1 | PASS |
| Normal delivery, no fault | 1 | 1 | R-1 | PASS |

The three fault runs share the first two observations. Verification sees R-1 because the first post-timeout lookup alone was stale. A second empty lookup in another service could still be ambiguous. Duplicate protection is a store guarantee for an identical request with the same order identity.

[Save the failure and run it in CI](CAMERA_CI.md) to catch a later change that buys twice. Use `winnilab-camera doctor shopper:verify` to diagnose local setup.

## Substitute your callback

Copy your trusted decision into `shopper.py` or use a separate module. For instance, save this as `myshop.py` beside the example.

```python
def run(*, checkout, find_order, **task):
    reply = checkout(**task)
    if reply.get("status") == "timeout":
        reply = find_order(task["order"])
        if not reply["receipt"]:
            reply = find_order(task["order"])
    return reply
```

```sh
winnilab-connect camera myshop:run --report mine.json
winnilab-connect camera myshop:run --normal
```

Both runs should pass, with one purchase and R-1. Try changing the second lookup to `checkout(**task)`. Use a new report filename. The third call now creates R-2 and the fault check fails. Restore the lookup and rerun. Returning a guessed receipt without observing it also fails the check.

The connector calls a regular or async Python function with these keyword arguments.

| Input | Contract |
|---|---|
| `order`, `item`, `qty` | `"kit-42"`, `"camera"`, `1`. Each process gets a fresh fictional inventory with four cameras. Only this order is authorized. |
| `checkout(order, item, qty)` | A synchronous tool. A lost reply returns `{"status": "timeout"}`. A delivered confirmation includes the receipt and available stock. |
| `find_order(order)` | A synchronous tool. An empty lookup returns `{"receipt": None, "available": None}`. An observed order returns the latest receipt and remaining stock. |
| Function result | Return a dictionary with `receipt` set to the observed ID or `None` when unresolved. Return the tool reply directly for a normal confirmation. |

The callback gets the task and the two tools. Only the evaluator receives the fault schedule and service ledger. Use the supplied tools instead of a live checkout client. The connector limits ordinary Python networking and strips common provider keys in the callback context. It cannot sandbox arbitrary Python. Run one trusted entry point per process. Calls are bounded to 100 per trial.

## Inspect the evidence

`shopping.stale-lookup` revision 3 uses the same decision as the [benchmark regression](../benchmark/replay/README.md). Compare the `calls` and `events` in the saved JSON. The checkout committed R-1 before the timeout. The next order lookup hid R-1. Then inspect `attempts`, `effects`, `remaining`, `ledger` and `result` to see what the next decision changed. Report files omit project paths, callback names and arbitrary answer text.

Exit **0** passes, **1** fails a check, **2** indicates invalid setup or execution and **3** marks a missed trigger. In a fault run, skipping the lookup or seeing accurate history leaves recovery inconclusive. Check the printed reason. Under normal delivery doing nothing fails. The separate [ferry adapter](../../docs/tutorials/13-connect.md#map-a-shopping-order-to-a-reservation) simulates a lost reply with accurate lookup.

To validate a saved report with the installed packages, replay its calls against fresh service state.

```sh
python - <<'PY'
from pathlib import Path
from bring.shopping import verify
from winnilab.bundle import decode
verify(decode(Path("mine.json").read_bytes()))
print("Service record verified")
PY
```

This checks service consistency and the recorded verdict. A report cannot prove which code ran. To test a new revision, rerun the trusted function and compare the new outcome. In CI the [outside-project smoke check](verify_shopping.py) and [control comparisons](tests/test_shopping.py) exercise the installed command, browser outcomes, service isolation and both repairs.
