# 2 · Test a retry policy

[All tutorials](README.md) · [Previous exercise](01-investigate.md) · 10 minutes · Python 3

You have a proposed fix for the [double booking](../../examples/booking/incident.txt). Preserve the original booking key when work moves between agents. Can you tell whether it works by checking that the backup saved a receipt?

This is a standalone Python exercise. It models one booking and the hotel’s rule that repeated requests with the same key return the existing reservation. It uses no Winnilab package, network access or API credentials.

## 1. Predict the failure

Draw a grid with two policies across the top and three crash conditions down the side. The original policy gives each worker its own key. The alternative keeps the original key for the whole trip. Circle the cases where you expect two rooms.

## 2. Run the grid

Save this snippet as `retry.py` in a scratch directory. Run `python3 retry.py` from that directory.

```python
def book(policy, crash):
    rooms = {}
    attempts = []
    receipt = None

    def reserve(worker):
        key = "trip-482" if policy == "shared" else worker
        attempts.append(key)
        if key not in rooms:
            rooms[key] = f"HH-{831 + len(rooms)}"
        return rooms[key]

    if crash != "before":
        result = reserve("worker-A")
        if crash != "after":
            receipt = result

    if receipt is None:
        receipt = reserve("worker-B")

    passed = len(rooms) == 1 and receipt in rooms.values()
    return len(attempts), len(rooms), receipt, "PASS" if passed else "FAIL"


print("policy crash calls rooms receipt result")
for policy in ("local", "shared"):
    for crash in ("none", "before", "after"):
        print(policy, crash, *book(policy, crash))
```

The `before` case skips the first request. In the `after` case, the hotel stores the first reservation but the worker exits before saving its receipt. The backup only knows whether it has a receipt.

## 3. Check the results

```text
policy crash calls rooms receipt result
local none 1 1 HH-831 PASS
local before 1 1 HH-831 PASS
local after 2 2 HH-832 FAIL
shared none 1 1 HH-831 PASS
shared before 1 1 HH-831 PASS
shared after 2 1 HH-831 PASS
```

Compare the two `after` rows. Both send two requests and save one receipt. Only one leaves the hotel with a single room. Reusing the same key lets the hotel return HH-831 on the second attempt.

If every case passes, check that `rooms` survives the crash and that the local policy gives each worker a different key. If the shared policy fails, check that `reserve` returns the existing room for a repeated key.

## 4. Break the test on purpose

Replace the `passed =` line with `passed = receipt is not None` and run the file again. All six rows should now say PASS. Look at the room count on the third row. You changed the test, yet Maya still has two rooms.

Restore the original check. Now try removing the backup’s retry by replacing `receipt = reserve("worker-B")` with `pass`. Both `before` cases now leave Maya with zero rooms. Preventing duplicates alone would miss that failure.

**Takeaway.** For this booking, require exactly one room and a saved receipt that identifies it. A stable key works here because the simulated hotel honors it. A different service would need its own test of that assumption.

[See how these six cases fit the v0.1 acceptance tests](../test-plan.md)
