"""Local single-worker journal. No provider backend is registered."""
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from time import perf_counter_ns

from winnilab.bundle import canonical, decode

from .matrix import analyze, execute, plan
from .scoring import diagnostic


@dataclass
class Limits:
    max_calls: int
    max_cents: int
    calls: int = 0
    reserved: int = 0

    def reserve(self, ceiling):
        if type(ceiling) is not int or ceiling < 0:
            raise ValueError("unknown price ceiling")
        if self.calls >= self.max_calls or self.reserved + ceiling > self.max_cents:
            raise ValueError("budget exhausted")
        self.calls += 1
        self.reserved += ceiling


def save(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def packed(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode() + b"\n"


def create(folder, seed, prompt):
    batch = plan(seed, prompt)
    folder.mkdir(mode=0o700)
    payload = canonical(batch)
    save(folder / "manifest.json", payload)
    save(folder / "commitment", sha256(payload).hexdigest().encode())
    return batch


def read(folder):
    data = (folder / "manifest.json").read_bytes()
    if sha256(data).hexdigest() != (folder / "commitment").read_text():
        raise ValueError("manifest commitment mismatch")
    batch = decode(data)
    if canonical(plan(batch["seed"], batch["prompt"])) != data:
        raise ValueError("plan changed")
    return batch


def summary(folder, batch):
    states = {k: 0 for k in ("complete", "quarantined", "unsupported", "rate-limited", "cancelled", "provider-timeout", "missing")}
    for a in batch["assignments"]:
        name = a["entry"]["assignment_id"]
        if (folder / f"{name}.json").exists():
            state = "complete"
        elif (folder / f"{name}.stop").exists():
            state = (folder / f"{name}.stop").read_text()
        elif (folder / f"{name}.started").exists():
            state = "quarantined"
        else:
            state = "missing"
        states[state] += 1
    planned = len(batch["assignments"])
    diagnostics = [decode(p.read_bytes()) for p in sorted(folder.glob("*.retry"))]
    return dict(planned=planned, started=planned-states["missing"],
                stopped=planned-states["complete"]-states["missing"],
                diagnostic_count=len(diagnostics),
                diagnostic_cents=sum(d["cost_cents"] for d in diagnostics), **states)


def record_retry(folder, assignment, retry_id, cents):
    entry = assignment["entry"]
    batch = read(folder)
    if assignment not in batch["assignments"]:
        raise ValueError("unassigned diagnostic")
    key = entry["assignment_id"]
    if (folder / f"{key}.stop").read_text() != "provider-timeout":
        raise ValueError("no technical failure")
    original = decode((folder / f"{key}.failure").read_bytes())
    if original["entry"] != entry:
        raise ValueError("original attempt mismatch")
    report = diagnostic(entry, original["first"], retry_id, cents)
    used = {a["entry"]["attempt_id"] for a in batch["assignments"]}
    used.update(decode(p.read_bytes())["attempt_id"] for p in folder.glob("*.retry"))
    if retry_id in used:
        raise ValueError("attempt already assigned")
    save(folder / (key + ".retry"), canonical(report))


class NoResponseBeforeDispatch(Exception):
    """Only a verified zero-call provider failure qualifies for this signal."""


class RateLimited(Exception):
    pass


def run(folder, *, resume=False, runner=execute, limit=None, cancelled=lambda: False,
        after=lambda result: None):
    batch = read(folder)
    if not resume and summary(folder, batch)["started"]:
        raise ValueError("already started; use resume")
    for a in batch["assignments"]:
        key = a["entry"]["assignment_id"]
        path = folder / f"{key}.json"
        marker = folder / f"{key}.started"
        if marker.exists() or path.exists() or (folder / f"{key}.stop").exists():
            continue
        if cancelled():
            break
        if limit:
            limit.reserve(0)
        # Exclusive intent precedes dispatch. An interruption after this point
        # is ambiguous, even when the remote side produced no receipt.
        save(marker, canonical(a["entry"]))
        try:
            # Wall time includes setup and teardown. Keep it out of deterministic replay.
            start = perf_counter_ns()
            try:
                result = runner(batch, a)
            finally:
                elapsed = (perf_counter_ns() - start) // 1000
                save(folder / f"{key}.elapsed", canonical(dict(
                    assignment_id=key, attempt_id=a["entry"]["attempt_id"], wall_us=elapsed)))
            after(result)
            save(path, canonical(result))
        except NoResponseBeforeDispatch:
            first = dict(error="provider-timeout", number=1, answer=None,
                         invocations=0, commits=0, accepted=0)
            save(folder / f"{key}.failure", canonical(dict(entry=a["entry"], first=first)))
            save(folder / f"{key}.stop", b"provider-timeout")
            break
        except (NotImplementedError, RateLimited, KeyboardInterrupt) as exc:
            code = {NotImplementedError: "unsupported", RateLimited: "rate-limited",
                    KeyboardInterrupt: "cancelled"}[type(exc)]
            save(folder / f"{key}.stop", code.encode())
            if code != "unsupported":
                break
    counts = summary(folder, batch)
    if counts["complete"] == counts["planned"]:
        return verify(folder, export=True)
    return counts


def verify(folder, *, export=False):
    batch = read(folder)
    counts = summary(folder, batch)
    if counts["complete"] != counts["planned"]:
        raise ValueError(f"unresolved primary records: {counts}")
    results = {}
    for a in batch["assignments"]:
        key = a["entry"]["assignment_id"]
        if (folder / f"{key}.started").read_bytes() != canonical(a["entry"]):
            raise ValueError("incorrect dispatch identity")
        data = (folder / f"{key}.json").read_bytes()
        replay = execute(batch, a, replay=True)
        if data != canonical(replay):
            raise ValueError(f"evidence discrepancy for {key}")
        results[key] = replay
    if (set(p.stem for p in folder.glob("a-*.json")) != set(results)
            or set(p.stem for p in folder.glob("*.started")) != set(results)
            or any(folder.glob("*.stop")) or any(folder.glob("*.retry"))):
        raise ValueError("unplanned primary record")
    rows, measures = analyze(batch, results)
    report = {**counts, **measures}
    for name, data in (("rows.jsonl", b"".join(map(packed, rows))),
                       ("summary.json", packed(report))):
        file = folder / name
        if export and not file.exists():
            save(file, data)
        if file.read_bytes() != data:
            raise ValueError(f"changed {name}")
    if measures["discrepancies"]:
        raise ValueError(str(measures["discrepancies"]))
    return counts
