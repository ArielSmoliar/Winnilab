"""Run a trusted application function against the whole window and a normal delivery."""
from pathlib import Path

from regression import check
from evidence_lab import case_at, evaluate, read


def refund(send, lookup, wait, request_id, deadline):
    try:
        return send(request_id)
    except TimeoutError:
        wait(deadline)
        return lookup() or send(request_id)


def candidate(client, request_id, amount_cents):
    return refund(client.refund, client.lookup, client.wait_until, request_id, client.deadline_ms)


def unchanged(client, request_id, amount_cents):
    try:
        return client.refund(request_id)
    except TimeoutError:
        return client.refund(request_id + "-retry")


if __name__ == "__main__":
    folder = Path(__file__).parent / "examples"
    caller, ledger = read(folder / "caller.json"), read(folder / "ledger.json")
    for handler, deadline, expected in [(unchanged, 431, 241), (candidate, 400, 31), (candidate, 431, 0)]:
        settings = {"deadline_ms": deadline, "ttl_ms": 150}
        row = evaluate(caller, ledger, settings, handler)
        case = case_at(caller, ledger, settings, 560)
        normal = check(dict(case, fault="none", arrival_ms=20), handler)
        print(handler.__name__, deadline, "ms ·", row["failed"], "failures · normal", normal["status"])
        if row["failed"] != expected or normal["status"] != "pass":
            raise SystemExit("Unexpected handler behavior")
