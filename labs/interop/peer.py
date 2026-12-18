"""Fictional Harbor House adapter. One fresh process per request prefix."""
import json
import sys


def exchange(data):
    mode = data["scenario"]
    ledger = []
    for request in data["requests"]:
        if request["method"] == "GET":
            version = "2" if mode == "unsupported" else "3"
            response = dict(status=200, body=dict(
                protocol_version="1.0", organization=dict(name="Harbor House", domain="harbor.example"),
                auth=dict(scopes={"bookings:write": "Book a room"}),
                extensions=dict(operations=[dict(version=version)])))
            continue
        if "bookings:write" not in data["scopes"]:
            response = dict(status=403, headers={"WWW-Authenticate":
                            'Bearer error="insufficient_scope", scope="bookings:write"'})
            continue
        headers = request["headers"]
        approval = headers.get("Poppy-Approval")
        if not approval or (mode == "changed" and 'revision="r1"' in approval):
            price = 6200 if approval else 4800
            op = dict(operation_id="op-1", revision="r2" if approval else "r1",
                      terms=dict(room="standard", currency="USD", amount_cents=price),
                      expires_at="2030-01-01T13:00:00Z")
            response = dict(status=403, body=dict(error="approval_required", operation=op))
            continue
        if not ledger or mode == "duplicate":
            higher = mode == "stale" or 'revision="r2"' in approval
            ledger.append(dict(receipt=f"R-{len(ledger)+1}", revision="r2" if higher else "r1",
                               amount_cents=6200 if higher else 4800))
        response = dict(status=200, body=ledger[-1])
    return dict(response=response, ledger=ledger)


if __name__ == "__main__":
    print(json.dumps(exchange(json.load(sys.stdin))))
