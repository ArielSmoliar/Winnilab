"""Two fictional auto insurance timelines on Winnilab's virtual clock."""
import argparse
from base64 import b64encode
from dataclasses import dataclass
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "src"))

from winnilab.bundle import canonical, decode
from winnilab.engine import Scheduler

MINUTE = 60_000
HOUR = 60 * MINUTE
DAY = 24 * HOUR
REQUEST = 6 * DAY + 9 * HOUR
END = 14 * DAY - MINUTE
WINDOWS = (24, 40, 48, 72)
DEMO = ROOT / "docs/demos/insurance.html"


@dataclass(frozen=True)
class Case:
    title: str
    left: str
    right: str
    question: str


CASES = {
    "crash": Case("Crash after 202", "In memory", "Saved before 202",
                  "Both endpoints return 202. The agent crashes a minute later. What survives when it restarts at hour 25?"),
    "outage": Case("Endpoint offline for 30 hours", "Original push only", "New reminder",
                   "The first push expires after 24 hours. Can a new one at hour 36 still help?"),
    "normal": Case("Normal delivery", "No push", "Push enabled",
                   "The driver never checks back. Does the agent learn about the request?"),
    "duplicate": Case("Duplicate delivery", "Single delivery", "Lost 202 and retry",
                      "The broker retries with the same ID. How many times does the agent ask for a photo?"),
    "resolved": Case("Driver already sent proof", "Request open", "Sent directly",
                     "The driver can upload a photo before the agent reads the request. Is a second upload necessary?"),
    "signout": Case("Sign-out after 202", "Still signed in", "Signed out",
                    "The driver signs out before the agent reads the request. What can the agent still do?"),
    "silence": Case("Driver never responds", "One alert", "Second alert",
                    "Can an agent draw attention to the deadline without sending a photo on its own?"),
}


def run(case, alternate, hours=72):
    """Only the named variable differs between paired runs. Times are absolute virtual ms."""
    if not isinstance(case, str) or case not in CASES or type(alternate) is not bool:
        raise ValueError("Unknown case or branch")
    if type(hours) is not int or hours not in WINDOWS:
        raise ValueError("Unknown deadline")
    clock = Scheduler()
    events, uploads = [], []
    seen = set()
    deadline = REQUEST + hours * HOUR
    signed_in = True
    queue = []
    disk = []
    saved = case == "crash" and alternate

    def record(kind, text, **data):
        events.append(dict(at_ms=clock.now, kind=kind, text=text, **data))

    def receive(identifier):
        # A push points to the request. Only the subsequent Session read reveals its terms.
        key = ("broker.example", identifier)
        duplicate = key in seen
        seen.add(key)
        if duplicate:
            record("duplicate", "The endpoint returns 202 again and skips the duplicate.", jti=identifier)
            return
        queue.append(identifier)
        if saved:
            disk.append(identifier)
        note = "The endpoint saves the task to disk" if saved else "The endpoint queues the task in memory"
        record("accepted", note + " and returns 202.", jti=identifier, durable=saved)
        clock.schedule(clock.now + 10 * MINUTE, "read")

    def accept(source):
        uploads.append(dict(source=source, at_ms=clock.now, receipt="R-1"))
        record("receipt", "The broker accepts the photo (receipt R‑1).", source=source)

    clock.schedule(9 * HOUR, "buy")
    clock.schedule(REQUEST, "request")
    clock.schedule(deadline, "deadline")
    clock.schedule(END, "end")
    for _, job in clock:
        now = clock.now
        if job == "buy":
            record("purchase", "Maya buys car insurance through her agent.")
        elif job == "request":
            record("request", f"The broker needs a photo of the car within {hours} hours.")
            if case == "normal" and not alternate:
                record("quiet", "No push channel is available. The agent has no scheduled check.")
            elif case == "outage":
                record("offline", "The endpoint is offline. All attempts fail until expiry.", jti="N1")
                clock.schedule(now + DAY, "expire")
                clock.schedule(now + 30 * HOUR, "online")
                if alternate:
                    clock.schedule(now + 36 * HOUR, "remind")
            else:
                receive("N1")
                if case == "crash":
                    clock.schedule(now + MINUTE, "crash")
                    clock.schedule(now + 25 * HOUR, "restart")
                elif alternate and case in ("signout", "resolved", "duplicate"):
                    clock.schedule(now + 5 * MINUTE, case)
        elif job == "expire":
            record("expired", "N1 expires. The broker stops retrying it.", jti="N1")
        elif job == "online":
            record("online", "The endpoint returns. There is no backlog to fetch.")
        elif job == "remind" and now < deadline and not uploads:
            record("reminder", "The request is still open. The broker sends a new push, N2.")
            receive("N2")
        elif job == "crash":
            queue.clear()
            record("crash", "The agent crashes. The saved task survives." if saved else
                   "The agent crashes and loses the task.")
        elif job == "restart":
            queue.extend(disk)
            if queue:
                record("resume", "The agent restarts and finds the pending task.")
                clock.schedule(now, "read")
            else:
                record("empty", "The agent restarts with an empty queue. The broker already got 202.")
        elif job == "duplicate":
            record("retry", "The 202 reply was lost. The broker retries N1.")
            receive("N1")
        elif job == "resolved":
            record("direct", "Maya sends the photo through the broker’s website.")
            accept("driver")
        elif job == "signout":
            signed_in = False
            record("signout", "Maya signs out and the agent loses access.")
        elif job == "read" and queue:
            identifier = queue.pop(0)
            if identifier in disk:
                disk.remove(identifier)
            if not signed_in:
                record("blocked", "The agent stops without reading the account or starting sign-in.")
            elif now >= deadline:
                record("late", "The agent checks the policy and finds the deadline has passed.")
            elif uploads:
                record("closed", "The agent checks the broker’s record. The photo is already on file.")
            else:
                record("read", "The agent reads the open request and deadline in a Session.")
                record("alert", "The agent asks Maya for the photo and permission to send it.")
                if case != "silence":
                    clock.schedule(now + 4 * HOUR, "reply")
                elif alternate:
                    clock.schedule(deadline - 12 * HOUR, "escalate")
        elif job == "escalate" and signed_in and not uploads:
            record("alert", "The agent warns Maya again with 12 hours left. She does not reply.")
        elif job == "reply" and signed_in and not uploads:
            if now >= deadline:
                record("too_late", "Maya responds after the deadline. The agent sends nothing.")
            else:
                record("consent", "Maya supplies the photo and approves one submission.")
                accept("agent")
        elif job == "deadline":
            record("met" if uploads else "missed", "The photo arrived in time. The policy stays active."
                   if uploads else "No photo arrived. The broker cancels the policy.")
        elif job == "end":
            record("end", "The policy is still active." if uploads else "The policy remains cancelled.")

    return dict(label=CASES[case].right if alternate else CASES[case].left,
                events=events, uploads=uploads, status="Active" if uploads else "Cancelled")


def compare(case, hours=72):
    return dict(format="winnilab-insurance/1", case=case, hours=hours,
                deadline_ms=REQUEST + hours * HOUR,
                runs=[run(case, alternate, hours) for alternate in (False, True)])


def verify(raw):
    data = decode(raw)
    if not isinstance(data, dict) or not isinstance(data.get("case"), str):
        raise ValueError("Expected a saved comparison")
    fresh = compare(data["case"], data.get("hours"))
    if canonical(data) != canonical(fresh):
        raise ValueError("Saved comparison differs from replay")
    return fresh


def render():
    cases = {name: dict(vars(case), windows={str(h): compare(name, h) for h in WINDOWS})
             for name, case in CASES.items()}
    icon = b64encode((ROOT / "src/winnilab/viewer/winni.png").read_bytes()).decode()
    template = (HERE / "viewer.html").read_text(encoding="utf8")
    return template.replace("@ICON@", icon).replace("@DATA@", canonical(cases).decode().replace("<", r"\u003c"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build")
    commands.add_parser("matrix")
    replay = commands.add_parser("verify")
    replay.add_argument("path", type=Path)
    export = commands.add_parser("run")
    export.add_argument("case", choices=CASES)
    export.add_argument("--hours", type=int, choices=WINDOWS, default=72)
    args = parser.parse_args()
    if args.command == "build":
        DEMO.write_text(render(), encoding="utf8")
    elif args.command == "matrix":
        for name in CASES:
            for hours in WINDOWS:
                pair = compare(name, hours)
                print(f"{name:10} {hours}h", *[r["status"] for r in pair["runs"]])
    elif args.command == "verify":
        try:
            with args.path.open("rb") as stream:
                raw = stream.read(512 * 1024 + 1)
                if len(raw) > 512 * 1024:
                    raise ValueError("Comparison exceeds 512 KiB")
                pair = verify(raw)
        except (ValueError, OSError) as error:
            parser.error(str(error))
        print("Both runs matched.", pair["case"], pair["hours"], "hours")
    else:
        sys.stdout.buffer.write(canonical(compare(args.case, args.hours)) + b"\n")
