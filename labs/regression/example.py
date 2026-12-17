"""A project-owned retry function with no simulator imports in its implementation."""
from pathlib import Path

from regression import check, reproduce
from winnilab import bundle


def issue_refund(send, request_id):
    """Example application code accepts a service callable via dependency injection."""
    try:
        return send(request_id)
    except TimeoutError:
        return send(request_id + "-retry")


def baseline(client, request_id, amount_cents):
    # The client is scoped to the requested amount in this service model.
    return issue_refund(client.refund, request_id)


def candidate(client, request_id, amount_cents):
    try:
        return client.refund(request_id)
    except TimeoutError:
        client.wait_until(client.deadline_ms)
        return client.lookup() or client.refund(request_id)


def main():
    root = Path(__file__).parent
    case = bundle._read(root / "refund.json")
    observed = bundle._read(root / "observed.json")
    incident = reproduce(case, baseline, observed)
    if incident["status"] != "fail":
        raise ValueError("Baseline no longer exhibits the disputed outcome")
    for name, inputs, handler, expected in (
        ("Unchanged control", case, baseline, "fail"),
        ("Candidate", case, candidate, "pass"),
        ("No fault (baseline)", dict(case, fault="none", arrival_ms=20), baseline, "pass"),
        ("No fault (candidate)", dict(case, fault="none", arrival_ms=20), candidate, "pass"),
        ("Lost request", dict(case, fault="dropped", arrival_ms=20), candidate, "pass"),
        ("Known limit", dict(case, arrival_ms=560), candidate, "fail"),
    ):
        result = check(inputs, handler)
        print(name, result["status"], len(result["ledger"]), "refund(s)")
        if result["status"] != expected:
            raise ValueError(f"{name} expected {expected}")


if __name__ == "__main__":
    main()
