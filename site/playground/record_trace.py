"""Optional Winnilab timing recorder. Run with Python 3.9+ in a private folder.

Wrap individual calls in 'with trace.call()'. Avoid wrapping the whole agent as
well as its calls. A context records elapsed time and status, never arguments,
return values or exception messages. Exceptions still reach the calling code.
"""
from contextlib import contextmanager
import json
from tempfile import NamedTemporaryFile
from time import perf_counter_ns


class Trace:
    def __init__(self):
        self._start = perf_counter_ns()
        self._rows = []

    @contextmanager
    def call(self):
        row = {"name": f"Call {len(self._rows) + 1}",
               "start_ms": (perf_counter_ns() - self._start) / 1_000_000}
        self._rows.append(row)
        try:
            yield
        except TimeoutError:
            row["status"] = "timeout"
            raise
        except BaseException:
            row["status"] = "error"
            raise
        else:
            row["status"] = "ok"
        finally:
            row["end_ms"] = (perf_counter_ns() - self._start) / 1_000_000

    def save(self):
        if not self._rows or any("end_ms" not in row for row in self._rows):
            raise ValueError("Finish at least one call and close all call blocks before saving.")
        with NamedTemporaryFile(mode="w", dir=".", prefix="trace-", suffix=".json",
                                encoding="utf-8", delete=False) as file:
            json.dump(self._rows, file, indent=2)
            return file.name


if __name__ == "__main__":
    # Offline practice. Replace the statements inside the blocks in your test.
    trace = Trace()
    with trace.call():
        orders = [{"id": i, "shipped": i % 3 == 0} for i in range(10000)]
    with trace.call():
        shipped = [order for order in orders if order["shipped"]]
    with trace.call():
        reply = f"{len(shipped)} orders have shipped."
    print("Open this file in Winnilab's Production trace import guide")
    print(trace.save())
