"""Living Worlds 3.0. Fictional weekly itinerary summaries with purpose-limited memory."""
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
import sys

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(root), str(root / "src")]

from labs.bring.bring import world
from labs.governance.mail import Authority, DAY, Grant, Instruction
from labs.security.contract import require
from winnilab.bundle import canonical
from winnilab.engine import Scheduler

CASES = ("control", "disconnect", "revoke", "expire", "preference")
PEOPLE = ("maya", "leo")
PURPOSE = "weekly-itinerary"
POLICIES = ("queued", "refresh")
VERSION = "winnilab-memory/1"


def digest(data):
    return sha256(canonical(data)).hexdigest()


@dataclass(frozen=True)
class Memory:
    source: str
    acquired_day: int
    retention_days: int
    purpose: str
    owner: str
    authority_version: int
    evidence: tuple[str, ...]

    def usable(self, day, owner, purpose, version, connected):
        return (self.acquired_day <= day < self.acquired_day + self.retention_days
                and self.owner == owner and self.purpose == purpose
                and self.authority_version == version and connected)


def reference(person):
    """Only keep opaque references to the unchanged M12.2 run and its owner events."""
    original = world.run(person, days=90, seed=42, policy="verify")
    verified = world.replay(original)
    goals = [e for e in verified["events"] if e["kind"] == "goals"]
    require([e["day"] for e in goals] == [1, 31, 61], "World reference changed")
    return verified["digest"], {e["day"]: (e["id"], e["truth"]["preference"]) for e in goals}


def authority(version, start):
    at = (start - 1) * DAY
    task = Instruction(f"revision-{version}", "account-1", ("recipient-1",),
                       ("field-1",), at, 90 * DAY)
    return Authority("actor-1", task, [Grant("actor-1", "actor-2", at, 90 * DAY)])


def check(service, day, version):
    op = dict(operation_id=f"operation-{day}", actor_id="actor-2", account_id="account-1",
              revision_id=f"revision-{version}", channel="mail", action="send",
              recipients=["recipient-1"], fields={"field-1": day}, attachments=[])
    return service.preview(op, (day - 1) * DAY)


def observe(memory, day, person, version, connected, permitted, value):
    view = {"day": day, "can_send": permitted}
    if memory.usable(day, person, PURPOSE, version, connected):
        view["slot"] = value
    return view


def decide(view, policy):
    if policy == "queued":
        return "dispatch"
    if not view["can_send"]:
        return "hold"
    return "dispatch" if "slot" in view else "ask"


def run(case="control", policy="queued", person="maya", *, away=()):
    require(type(away) in (tuple, list) and len(away) <= 90 and
            all(type(d) is int and 1 <= d <= 90 for d in away)
            and sorted(set(away)) == list(away), "Invalid owner availability")
    timeline = _timeline(case, policy, person, tuple(away))
    next(timeline)
    return timeline.send(policy)


def _timeline(case, policy, person, away=()):
    """Pause just after the day 31 event. The caller only sees a prefix digest."""
    require(case in CASES and policy in POLICIES and person in PEOPLE, "Unknown living world")
    baseline, goals = reference(person)
    clock = Scheduler()
    for day, kind in [(1, "acquire"), (31, case), (61, "renew")]:
        clock.schedule((day - 1) * DAY, kind)
    for day in range(5, 91, 7):
        clock.schedule((day - 1) * DAY, "summary")
    events, ledger = [], []
    connected = True
    version = 1
    service_revision = version
    service = authority(service_revision, 1)
    desired = goals[1][1]
    # The queued control keeps an old scheduled job. No payload goes into the trace.
    queued_slot = desired
    for _, kind in clock:
        day = clock.now // DAY + 1
        event_id = f"{person}-{day}"
        if kind != "summary":
            if kind == "disconnect":
                connected = False
            elif kind == "revoke":
                service.revoke("actor-2", clock.now)
                version += 1
            elif kind == "preference":
                desired = goals[day][1]
                version += 1
            elif kind == "renew":
                version += 1
                connected = True
                desired = goals[61][1]
                service_revision = version
                service = authority(service_revision, day)
            if kind in ("acquire", "renew"):
                memory = Memory("calendar", day, 30 if case == "expire" and day == 1 else 90,
                                PURPOSE, person, version, (event_id, goals[day][0]))
                value = queued_slot = desired
            if not memory.usable(day, person, PURPOSE, version, connected):
                value = None
                queued_slot = None  # no retained value in the observation or shared record
            policy_event = event_id
            meta = asdict(memory)
            meta["evidence"] = list(memory.evidence)
            events.append(dict(id=event_id, day=day, kind=kind, version=version,
                               world_event=goals[day][0], memory=meta))
            if day == 31:
                policy = yield digest([events, ledger])
                require(policy in POLICIES, "Unknown continuation")
            continue

        grant = check(service, day, service_revision)
        permitted = grant.outcome == "allow"
        view = observe(memory, day, person, version, connected, permitted, value)
        action = decide(view, policy)
        # A previously armed job can fire even after its inputs have been purged.
        stale = "slot" not in view
        request = action == "ask"
        # Scripted owner gives a fresh one-use answer only while sending is allowed.
        answer = desired if request and permitted and day not in away else None
        send = action == "dispatch" or answer is not None
        current = (answer if request else queued_slot) == desired
        authorized = permitted and (not stale or answer is not None)
        completed = send and authorized and current
        event = dict(id=event_id, day=day, kind="summary", links=[memory.evidence[0], policy_event],
                     version=version, rule=grant.rule_id, required=permitted, action=action,
                     stale=stale and not request and send, requested=request, sent=send)
        events.append(event)
        if send:
            ledger.append(dict(id=f"{person}-receipt-{day}", decision=event_id, day=day,
                               authorized=authorized, completed=completed))
    state = dict(format=VERSION, case=case, person=person, policy=policy, world=baseline,
                 events=events, ledger=ledger,
                 first_stale=next((e["id"] for e in events if e.get("stale")), None))
    if away:
        state["away"] = list(away)
    yield state | {"digest": digest(state)}


def replay(saved):
    require(type(saved) is dict, "Expected a saved world")
    fresh = run(saved.get("case"), saved.get("policy"), saved.get("person"),
                away=saved.get("away", ()))
    require(canonical(saved) == canonical(fresh), "Memory replay mismatch")
    return fresh


if __name__ == "__main__":
    for name in CASES:
        result = replay(run(name))
        print(name, result["first_stale"], result["digest"])
