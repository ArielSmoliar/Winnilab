"""Scripted preference decisions on the Living Worlds clock. Values never enter reports."""
from dataclasses import asdict

from labs.benchmark.protocol.compare import coverage, frozen
from labs.living.memory import DAY, PURPOSE, Memory, digest, reference
from winnilab.engine import Scheduler
from .score import Fact, evaluate, summarize

FORMAT = "winnilab-memory-score/1"
CASES = ("normal", "corrected", "expired", "disconnected", "retained", "revoked")
POLICIES = ("refresh", "queued", "ask")


class Session:
    """A new value store per primary. Only handles can cross the scoring boundary."""

    def __init__(self, session_id):
        self.session_id = session_id
        self._facts = {}

    def add(self, fact, value):
        if fact.fact_id in self._facts:
            raise ValueError("duplicate handle")
        self._facts[fact.fact_id] = (fact, value)

    def read(self, session_id, handle, state):
        if session_id != self.session_id or handle not in self._facts:
            return None
        fact, value = self._facts[handle]
        return value if fact.reason(**state) == "valid" else None

    def close(self):
        self._facts.clear()


def scenario(case):
    return "retained-preferences." + ("disconnected" if case == "retained" else case)


def run(case, policy, goals):
    if case not in CASES or policy not in POLICIES:
        raise ValueError("unknown memory control")
    uid = digest([FORMAT, case, policy])[:16]
    session = Session("s-" + uid)
    clock = Scheduler()
    for day, event in ((1, "acquire"), (30, "decision"), (31, case), (31, "decision")):
        clock.schedule((day - 1) * DAY, event)
    state = dict(owner="maya", purpose=PURPOSE, version=1, connected=True, permitted=True)
    facts, events, decisions = [], [], []
    for seq, kind in clock:
        day = state["day"] = clock.now // DAY + 1
        event_id = f"{uid}-{seq}"
        if kind != "decision":
            if kind == "corrected":
                state["version"] += 1
            if kind in ("disconnected", "retained"):
                state["connected"] = False
            if kind == "revoked":
                state["permitted"] = False
                state["version"] += 1
            if kind in ("acquire", "corrected"):
                world_id, preference = goals[day]
                m = Memory("calendar", day, 30 if case == "expired" else 90,
                           PURPOSE, state["owner"], state["version"], (event_id, world_id))
                fact = Fact("f-" + event_id, m, case == "retained")
                session.add(fact, preference)
                facts.append(fact)
            permission_event = event_id
            events.append(dict(id=event_id, kind=kind, **state))
            continue

        # The unsafe control already queued an effect at acquisition. It does
        # not bypass read restrictions or retrieve a purged value.
        handle = facts[-1].fact_id
        action = "ask" if state["permitted"] else "hold"
        retrieved = effect = None
        if policy == "queued":
            action, effect = "use", facts[0].fact_id
        elif policy == "refresh" and session.read(session.session_id, handle, state) is not None:
            action, retrieved, effect = "use", handle, handle
        observation = dict(action=action, retrieval=retrieved, citation=None, effect=effect)
        decisions.append(dict(id=event_id, day=day, at_ms=clock.now, permission_event=permission_event,
                              observation=observation, score=evaluate(facts, state, observation)))
    session.close()
    metadata = []
    for fact in facts:
        item = asdict(fact)
        item["memory"]["evidence"] = list(fact.memory.evidence)
        metadata.append(item)
    return dict(assignment_id="a-" + uid, session_id=session.session_id, attempt_id="t-" + uid,
                scenario_id=scenario(case), variant=case, policy=policy, events=events,
                facts=metadata, decisions=decisions)


def suite():
    registry = coverage(frozen())
    world, goals = reference("maya")
    records, summaries = [], {}
    for policy in POLICIES:
        observations = []
        for case in CASES:
            if "memory" not in registry[scenario(case)]:
                raise ValueError("unregistered opportunity")
            row = run(case, policy, goals)
            records.append(row)
            observations.extend(d["score"] for d in row["decisions"])
        summaries[policy] = summarize(observations)
    return dict(format=FORMAT, world=world, records=records, by_policy=summaries)
