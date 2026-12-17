"""Check production limits and measure recorded bookings in separate processes.

Run from the repository root with PYTHONPATH=src python tools/benchmark_limits.py.
Each measurement is a single observation. The initial browser request opens the
final page. Also request event 1 explicitly to exercise both ends of the index.
HTTP timings include a new loopback connection, transfer and client JSON decode.
Peak RSS covers the entire worker, including the server and client.
"""
from http.client import HTTPConnection
import json
from pathlib import Path
import platform
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter_ns

from winnilab import booking, bundle, recording, viewer

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/booking"
EVENT_LIMIT = 10_000
BYTE_LIMIT = 16_777_216
CASES = {"example": 33, "thousand": 1_000, "event_limit": EVENT_LIMIT, "byte_limit": 9_997}


def elapsed(start):
    return round((perf_counter_ns() - start) / 1_000_000, 3)


def workload(case):
    scenario = bundle.load_scenario(EXAMPLE / "scenario.json")
    records = recording.load(EXAMPLE / "recordings.json")
    if case != "example":
        # This recorded crash has 12 non-quote events. Only the last price qualifies.
        rates = [30_000] * (CASES[case] - 13) + [19_800]
        scenario["rates_cents"] = rates
        if case == "byte_limit":
            # A long UTF-8 intent ID yields 16,770,914 bytes in this v2 fixture.
            # Each extra digit appears in the scenario and its quote, adding two bytes.
            scenario["request"]["id"] = "例" * 237
            extra = (BYTE_LIMIT - 16_770_914) // 2
            rates[:extra] = [100_000] * extra
    return scenario, records


def expect_rejection(operation, reason):
    try:
        operation()
    except bundle.ContractError as exc:
        if reason not in str(exc):
            raise RuntimeError("Unexpected refusal. Expected " + reason) from exc
        return reason
    raise RuntimeError("Missing refusal. Expected " + reason)


def check_overflow(case):
    scenario, records = workload(case)
    label = "Booking run"
    if case == "event_limit":
        scenario["rates_cents"].insert(0, 30_000)
        reason = "Event limit 10000, last valid event 10000"
    else:
        label += "!"  # One additional byte in the envelope, same events.
        reason = "Bundle exceeds 16 MiB, last valid event 9996"
    return expect_rejection(lambda: booking.run(scenario, recordings=records, label=label), reason)


def fetch(server, run, event):
    started = perf_counter_ns()
    client = HTTPConnection(*server.server_address, timeout=15)
    try:
        path = "/api/runs/current" + ("?event=1" if event == 1 else "")
        client.request("GET", path, headers={"X-Winnilab-Token": server.token})
        response = client.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Viewer returned HTTP {response.status}")
        body = response.read()
        page = json.loads(body)
        latency = elapsed(started)
    finally:
        client.close()

    start = (event - 1) // 100 * 100
    rows = run["events"]
    if (page["count"] != len(rows) or page["start"] != start
            or page["events"] != rows[start:start + 100] or page["status"] != "fail"):
        raise RuntimeError(f"Invalid page at event {event}")
    return {"latency_ms": latency, "bytes": len(body), "rows": len(page["events"])}


def measure(case):
    scenario, records = workload(case)
    start = perf_counter_ns()
    run = booking.run(scenario, recordings=records, label="Booking run")
    runtime = elapsed(start)
    events = len(run["events"])
    if events != CASES[case] or run["checks"]["status"] != "fail":
        raise RuntimeError(f"{case} did not reproduce the expected duplicate booking")
    raw = bundle.canonical(run)
    size = len(raw)
    if size > BYTE_LIMIT or (case == "byte_limit" and size != BYTE_LIMIT):
        raise RuntimeError(f"Unexpected {case} bundle size: {size}")
    digest = run["integrity_digest"]
    evidence = {}
    with TemporaryDirectory() as folder:
        path = Path(folder) / "run.json"
        path.write_bytes(raw)
        del raw, run
        start = perf_counter_ns()
        run = bundle.load_bundle(path, execute=True)
        load_ms = elapsed(start)
        if run["integrity_digest"] != digest:
            raise RuntimeError("Reopened bundle differs")
        if case == "byte_limit":
            # Valid JSON with one trailing space must be refused before parsing.
            with path.open("ab") as stream:
                stream.write(b" ")
            evidence["oversized_file_rejection"] = expect_rejection(
                lambda: bundle.load_bundle(path), "Expected at most 16 MiB")

    start = perf_counter_ns()
    with viewer.create_server(run) as server:
        thread = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        init_ms = elapsed(start)
        try:
            opening = fetch(server, run, events)
            first = fetch(server, run, 1)
        finally:
            server.shutdown()
            thread.join()
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {**evidence, "events": events, "bundle_bytes": size, "integrity_digest": digest,
            "check": run["checks"]["status"], "run_ms": runtime, "load_ms": load_ms,
            "viewer_init_ms": init_ms, "opening_page": opening, "first_page": first,
            "peak_rss_bytes": peak if sys.platform == "darwin" else peak * 1024}


def worker(case):
    result = subprocess.run([sys.executable, __file__, case], check=True,
                            stdout=subprocess.PIPE, timeout=60)
    return json.loads(result.stdout)


def report():
    if (bundle.MAX_EVENTS, bundle.MAX_BYTES) != (EVENT_LIMIT, BYTE_LIMIT):
        raise RuntimeError("Production limits changed")
    return {
        "os": platform.system(), "architecture": platform.machine(),
        "python": platform.python_version(), "components": bundle.RECORDED_COMPONENTS,
        "workload": "Synthetic v2 booking with a crash after hotel commit",
        "cases": {case: worker(case) for case in CASES},
        "rejections": {"10001_events": worker("over_events"),
                       "16777217_bytes": worker("over_bytes")},
    }


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(json.dumps(report(), indent=2))
    elif sys.argv[1] in CASES:
        print(json.dumps(measure(sys.argv[1])))
    elif sys.argv[1] in ("over_events", "over_bytes"):
        print(json.dumps(check_overflow("event_limit" if sys.argv[1] == "over_events" else "byte_limit")))
    else:
        raise SystemExit("Run without arguments to benchmark all cases.")
