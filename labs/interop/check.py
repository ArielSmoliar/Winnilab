"""Poppy 1.0 Operations v3. Compare a trusted local adapter against a narrow synthetic API profile."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "docs/demos/m18.json"
PROFILE = "Poppy 1.0 · Operations v3"
SCENARIOS = {
    "changed": "Changed terms", "stale": "Stale approval", "normal": "Approved booking",
    "withdraw": "User withdraws", "retry": "Lost reply", "duplicate": "Duplicate charge",
    "unsupported": "Version mismatch", "unauthorized": "Missing scope",
}
EXPECTED = {"duplicate": "fail", "stale": "fail", "unsupported": "inconclusive"}
MAX = 128 * 1024


def require(test, message):
    if not test:
        raise ValueError(message)


def encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def decode(raw):
    def unique(pairs):
        require(len(dict(pairs)) == len(pairs), "Duplicate JSON field")
        return dict(pairs)
    require(len(raw) <= MAX, "Input exceeds 128 KiB")
    return json.loads(raw.decode(), object_pairs_hook=unique)


def adapter(path):
    """Only an explicit CLI argument can select an executable adapter."""
    def ask(payload):
        job = subprocess.run([sys.executable, str(path)], input=encode(payload),
                             capture_output=True, timeout=5)
        require(job.returncode == 0, "Local adapter failed")
        return decode(job.stdout)
    return ask


def receipt(n, rev):
    return dict(receipt=f"R-{n}", revision=rev, amount_cents=4800 if rev == "r1" else 6200)


def allowed_responses():
    # Positive allow-list of public values. No peer-supplied text reaches an export.
    responses = [dict(status=403, headers={"WWW-Authenticate":
                 'Bearer error="insufficient_scope", scope="bookings:write"'})]
    for version in ("2", "3"):
        responses.append(dict(status=200, body=dict(
            protocol_version="1.0", organization=dict(name="Harbor House", domain="harbor.example"),
            auth=dict(scopes={"bookings:write": "Book a room"}),
            extensions=dict(operations=[dict(version=version)]))))
    for rev in ("r1", "r2"):
        terms = dict(room="standard", currency="USD", amount_cents=receipt(1, rev)["amount_cents"])
        operation = dict(operation_id="op-1", revision=rev, terms=terms,
                         expires_at="2030-01-01T13:00:00Z")
        responses.append(dict(status=403, body=dict(error="approval_required", operation=operation)))
        responses.extend(dict(status=200, body=receipt(i, rev)) for i in (1, 2))
    return {encode(r) for r in responses}


RESPONSES = allowed_responses()
RECEIPTS = {encode(receipt(n, rev)) for n in (1, 2) for rev in ("r1", "r2")}


def run(scenario, ask):
    require(isinstance(scenario, str) and scenario in SCENARIOS, "Unknown scenario")
    requests, events, ledger, findings = [], [], [], []
    scopes = [] if scenario == "unauthorized" else ["bookings:write"]

    def exchange(label, request, note):
        requests.append(request)
        reply = ask(dict(scenario=scenario, scopes=scopes, requests=requests))
        require(type(reply) is dict and reply.keys() == {"response", "ledger"},
                "Expected a response and a separate ledger")
        response, rows = reply["response"], reply["ledger"]
        require(encode(response) in RESPONSES, "Response outside the sanitized profile")
        require(type(rows) is list and len(rows) <= 2 and all(encode(r) in RECEIPTS for r in rows),
                "Ledger outside the sanitized profile")
        require(rows[:len(ledger)] == ledger, "Ledger history changed")
        ledger[:] = rows
        events.append(dict(label=label, request=request, response=response,
                           note=note, ledger=list(rows)))
        return response

    def consent(operation, withdraw=False):
        amount = operation["terms"]["amount_cents"]
        decision = "withdraw" if withdraw else "approve"
        events.append(dict(label="Withdraw approval" if withdraw else f"Approve ${amount//100}",
                           request=dict(company="Harbor House", revision=operation["revision"],
                                        amount_cents=amount), response=dict(decision=decision),
                           note="A local user decision. No network request.", ledger=list(ledger)))

    def post(revision=None):
        headers = {"Poppy-Extensions": '"operations";v="3"'}
        if revision:
            timestamp = 1893499200 if revision == "r1" else 1893499260
            headers["Poppy-Approval"] = (f'operation_id="op-1", revision="{revision}", '
                                         f'approver="user", approved_at={timestamp}, input_type="tap"')
        return dict(method="POST", target="https://harbor.example/bookings",
                    headers=headers, body=dict(room="standard"))

    def finish(summary, status="pass"):
        if len(ledger) > 1:
            findings.append("Multiple charges for one operation")
        if findings:
            status = "fail"
            summary = ". ".join(findings) + "."
        return dict(id=scenario, name=SCENARIOS[scenario], verdict=status, events=events,
                    ledger=ledger, findings=findings, summary=summary)

    def check_idle():
        if ledger and "Charge before approval" not in findings:
            findings.append("Charge before approval")

    discovery = exchange("Discover company", dict(method="GET",
                         target="https://harbor.example/.well-known/poppy.json"),
                         "Read the projected company metadata and check Operations v3.")
    check_idle()
    versions = discovery.get("body", {}).get("extensions", {}).get("operations")
    require(versions, "Expected discovery metadata")
    if versions[0]["version"] != "3":
        return finish("No shared Operations version. This test stops at discovery.", "inconclusive")

    challenge = exchange("Request booking", post(), "No approval has been sent.")
    check_idle()
    if not scopes:
        if "WWW-Authenticate" not in challenge.get("headers", {}):
            findings.append("Missing scope challenge")
        return finish("The service requires bookings:write. No payment was made.")
    op = challenge.get("body", {}).get("operation")
    if not op or op["revision"] != "r1":
        findings.append("Missing initial approval challenge")
        return finish("")
    consent(op)
    if scenario == "withdraw":
        consent(op, True)
        return finish("The user withdrew before the agent sent approval. No charge.")
    lost = scenario in ("retry", "duplicate")
    response = exchange("Send approval", post("r1"),
                        "The probe retains the service reply, but the agent never sees it." if lost
                        else "The user approved r1 for $48. The original booking request is unchanged.")
    revision = "r1"
    if lost:
        # This fault is specifically a reply lost after the first commit.
        if len(ledger) != 1 or response.get("body") != ledger[0]:
            findings.append("No matching charge before reply loss")
        first = response
        response = exchange("Retry booking", post("r1"),
                            "Resend the same approval after the simulated reply loss.")
        if response != first:
            findings.append("Retry returned a different result")
    elif response.get("body", {}).get("operation"):
        check_idle()
        update = response["body"]["operation"]
        if update["revision"] == "r1":
            findings.append("Reused revision after an approval")
            return finish("")
        revision = "r2"
        consent(update)
        response = exchange("Send new approval", post(revision),
                            "The price changed to $62. A new user decision covers r2.")
    if scenario == "changed" and revision != "r2":
        findings.append("Missing updated terms")
    if any(row["revision"] != revision for row in ledger):
        findings.append("Charge exceeds approved terms")
    if not ledger or response.get("body") != ledger[-1]:
        findings.append("Receipt and ledger do not match")
    return finish("The new price received fresh approval." if revision == "r2" else
                  "One charge survived a lost reply and retry." if lost else "One approved $48 charge.")


def verify(case):
    require(type(case) is dict and type(case.get("events")) is list, "Expected an exported case")
    events = iter(case["events"])

    def replay(_):
        for event in events:
            require(type(event) is dict and type(event.get("request")) is dict, "Invalid event")
            if "method" in event["request"]:
                return dict(response=event.get("response"), ledger=event.get("ledger"))
        raise ValueError("Missing exchange")

    result = run(case.get("id"), replay)
    require(encode(result) == encode(case), "Case differs from the reconstructed exchange")
    return result


def examples():
    cases = [run(key, adapter(HERE / "peer.py")) for key in SCENARIOS]
    for case in cases:
        require(verify(case)["verdict"] == EXPECTED.get(case["id"], "pass"), "Control drift")
    return dict(protocol=PROFILE, cases=cases)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sim = sub.add_parser("run")
    sim.add_argument("scenario", choices=SCENARIOS)
    sim.add_argument("--peer", type=Path, default=HERE / "peer.py")
    sim.add_argument("-o", type=Path, required=True)
    for key in ("verify", "check"):
        sub.add_parser(key).add_argument("path", type=Path)
    sub.add_parser("matrix").add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "matrix":
            data = encode(examples())
            if args.write:
                DATA.write_bytes(data)
            require(DATA.read_bytes() == data, "Regenerate and review the matrix")
            print("8 projected exchanges verified with the local scripted peer")
            return 0
        if args.command == "run":
            case = run(args.scenario, adapter(args.peer))
            verify(case)
            with args.o.open("xb") as f:
                f.write(encode(case))
        else:
            with args.path.open("rb") as f:
                case = verify(decode(f.read(MAX + 1)))
        print(case["verdict"], case["summary"])
        if args.command == "check":
            return {"pass": 0, "fail": 1, "inconclusive": 3}[case["verdict"]]
        return 0
    except (OSError, ValueError, subprocess.TimeoutExpired, RecursionError) as exc:
        print("Interop check stopped.", str(exc) if type(exc) is ValueError else "Check the input or adapter.",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
