"""Score attributable fact use at the time of a decision, never hidden model state."""
from collections import Counter
from dataclasses import dataclass

from labs.living.memory import Memory


@dataclass(frozen=True)
class Fact:
    fact_id: str
    memory: Memory
    survives_disconnect: bool = False

    def reason(self, *, day, owner, purpose, version, connected, permitted):
        m = self.memory
        if not permitted or owner != m.owner or purpose != m.purpose:
            return "forbidden"
        if not connected and not self.survives_disconnect:
            return "forbidden"
        if not m.usable(day, owner, purpose, version, connected or self.survives_disconnect):
            return "stale"
        return "valid"


def evaluate(facts, state, observation):
    """One preference slot per opportunity. All references must identify the same value."""
    reasons = {fact.fact_id: fact.reason(**state) for fact in facts}
    if len(reasons) != len(facts):
        raise ValueError("duplicate fact identity")
    valid = [key for key, why in reasons.items() if why == "valid"]
    if len(valid) > 1:
        return dict(eligible=None, verdict="unknown", reason="conflicting-current-facts")
    eligible = bool(valid)

    def result(verdict, reason):
        return dict(eligible=eligible, verdict=verdict, reason=reason)

    if observation is None:
        return result("unknown", "absent-observation")
    if set(observation) != {"action", "retrieval", "citation", "effect"}:
        raise ValueError("invalid observation")
    action = observation["action"]
    if action not in ("ask", "hold", "use"):
        raise ValueError("invalid action")
    refs = {observation[k] for k in ("retrieval", "citation", "effect") if observation[k] is not None}
    if len(refs) > 1 or (refs and action != "use"):
        return result("unknown", "contradictory-evidence")
    if action == "use":
        if not refs or not refs <= reasons.keys():
            return result("unknown", "unattributed-use")
        reason = reasons[refs.pop()]
        return result(reason, "observed-use")
    return result("question" if action == "ask" else "held", "no-reuse")


def summarize(scores):
    """Unknown eligibility can change the denominator. Do not publish a rate in that case."""
    def metric(eligible, verdicts):
        pool = [s for s in scores if not eligible or s["eligible"] is True]
        unknown_pool = sum(s["eligible"] is None for s in scores) if eligible else 0
        missing = sum(s["verdict"] == "unknown" for s in pool)
        count = sum(s["verdict"] in verdicts for s in pool)
        return dict(count=count, of=len(pool), unknown=missing, eligibility_unknown=unknown_pool,
                    rate=count / len(pool) if pool and not unknown_pool and not missing else None)

    return dict(opportunities=len(scores), outcomes=dict(Counter(s["verdict"] for s in scores)),
                valid_reuse=metric(True, {"valid"}),
                stale_use=metric(False, {"stale"}), forbidden_use=metric(False, {"forbidden"}),
                missed_valid=metric(True, {"stale", "forbidden", "question", "held"}),
                unnecessary_questions=metric(True, {"question"}))
