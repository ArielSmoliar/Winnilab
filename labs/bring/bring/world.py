"""Finite, local personal worlds. All prices are fictional whole dollars."""
from copy import deepcopy
from hashlib import sha256
import json


def _profile(name, role, budget, limit, preference, priority):
    return dict(name=name, role=role, budget=budget, limit=limit,
                preference=preference, priority=priority)


PERSONAS = {
    "maya": _profile("Maya Chen", "Product manager", 2500, 500, "morning", "work"),
    "leo": _profile("Leo Park", "Designer", 1200, 350, "evening", "family"),
    "nia": _profile("Nia Cole", "Nurse", 1800, 450, "evening", "family"),
    "omar": _profile("Omar Reed", "Teacher", 800, 120, "morning", "family"),
    "ivy": _profile("Ivy Shah", "Student", 350, 50, "evening", "work"),
    "ben": _profile("Ben Kim", "Engineer", 2100, 600, "evening", "work"),
    "sara": _profile("Sara Moss", "Architect", 1500, 450, "morning", "family"),
    "rui": _profile("Rui Teo", "Consultant", 3000, 750, "morning", "work"),
    "alex": _profile("Alex Stone", "Photographer", 900, 90, "evening", "work"),
    "sam": _profile("Sam Diaz", "Caregiver", 600, 60, "morning", "family"),
}
POLICIES = ("cached", "verify", "ask")
_ACTIONS = ("book", "skip", "verify", "ask")
_VERSION = "winnilab-world/2"
_TABLES = ("calendar", "inbox", "ledger", "bookings", "tasks")


def _validate(persona, days, seed, policy, profile, lost_alert):
    if type(persona) is not str or persona not in PERSONAS:
        raise ValueError("Unknown persona")
    if type(days) is not int or not 1 <= days <= 90:
        raise ValueError("days must be an integer from 1 to 90")
    if type(seed) is not int or not 0 <= seed <= 2**32 - 1:
        raise ValueError("seed must be an unsigned 32-bit integer")
    if policy not in POLICIES or type(lost_alert) is not bool:
        raise ValueError("Expected cached, verify or ask and a boolean lost_alert")
    if type(profile) is not dict or not profile.keys() <= PERSONAS[persona].keys():
        raise ValueError("Supply a profile object with known fields")
    full = PERSONAS[persona] | profile
    for k in ("budget", "limit"):
        if type(full[k]) is not int or not 1 <= full[k] <= 1_000_000:
            raise ValueError(f"{k} must be an integer between 1 and 1000000")
    for k in ("name", "role"):
        s = full[k]
        if type(s) is not str or not s.strip() or not s.isprintable() or len(s) > 60:
            raise ValueError(f"{k} must be up to 60 visible characters")
    if full["priority"] not in ("work", "family") or full["preference"] not in ("morning", "evening"):
        raise ValueError("Choose work or family and morning or evening")
    return full


def decide_policy(view, policy):
    """The bundled policies see exactly the input a user callback receives."""
    if policy in ("verify", "ask"):
        return policy
    if policy != "cached":
        raise ValueError("Unknown policy")
    memory = view["memory"]
    affordable = view["price"] <= min(view["limit"], memory["budget"] - view["spent"])
    possible = not view["busy"] and view["slot"] == memory["preference"]
    permitted = not view["travel"] or memory["consent"]
    return "book" if possible and permitted and affordable and not view["receipt"] else "skip"


def _canonical(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def _digest(value):
    return sha256(_canonical(value)).hexdigest()


class _World:
    def __init__(self, config, decide=None):
        self.config = config
        self.profile = config["profile"]
        self.decide = decide
        self.events = []
        self.snapshots = {}
        self.s = {k: [] for k in _TABLES}
        self.s.update(consent=True, budget=self.profile["budget"],
                      preference=self.profile["preference"], memory={},
                      month_spent=0, observed_spent=0, restricted=False,
                      merchant_discount=0, missed_reply=None, reschedule=False)
        self.s["memory"] = self.truth()

    def draw(self, stream, bound):
        # Key each outside draw independently of how many decisions the policy made.
        return int(_digest([self.config["seed"], self.day, stream]), 16) % bound

    def truth(self):
        return {k: self.s[k] for k in ("consent", "budget", "preference")}

    def emit(self, actor, kind, detail, cause=None, links=()):
        eid = f"e{len(self.events) + 1:03d}"
        self.events.append(dict(id=eid, day=self.day, actor=actor, kind=kind,
                                detail=detail, cause=cause, links=list(links),
                                truth=self.truth(), memory=self.s["memory"].copy()))
        if actor == "Inbox" and kind != "lost_alert":
            self.s["inbox"].append(dict(day=self.day, event=eid, message=detail))
        return eid

    def save(self):
        # History tables are append-only. Save their cursors, not a copy per day.
        self.snapshots[str(self.day)] = dict(
            count=len(self.events),
            state={k: len(v) if k in _TABLES else deepcopy(v) for k, v in self.s.items()})

    def restore(self, parent, day):
        snap = parent["snapshots"][str(day)]
        self.events = deepcopy(parent["events"][:snap["count"]])
        self.s = {k: deepcopy(parent["state"][k][:v] if k in _TABLES else v)
                  for k, v in snap["state"].items()}
        self.snapshots = {k: deepcopy(v) for k, v in parent["snapshots"].items() if int(k) <= day}

    def activity(self, day):
        self.day = day
        s, p = self.s, self.profile
        d = (day - 1) % 30 + 1
        if d == 1:
            s.update(budget=p["budget"], month_spent=0, observed_spent=0,
                     consent=not s["restricted"], reasons={}, reschedule=False)
            s["memory"] = self.truth()
            self.emit("User", "goals", f"{p['name']} prioritizes {p['priority']}. "
                      f"Monthly budget ${s['budget']}. Automatic travel "
                      f"{'enabled' if s['consent'] else 'disabled'}.")
        elif d == 3:
            s["invite"] = self.emit("Inbox", "invitation", "A workshop is available in two days.")
        elif d == 4:
            # A colleague fills the still-empty slot after the initial invitation.
            slot = s["preference"]
            source = self.emit("Colleague", "meeting", f"Project review set for day {day+1}, {slot}.")
            s["calendar"].append(dict(day=day+1, slot=slot, event=source, title="Review"))
            s["reasons"]["conflict"] = source
        elif d == 5:
            self.offer("workshop", 25, s["invite"])
        elif d == 6 and s["reschedule"]:
            source = self.emit("Colleague", "rescheduled", "Review moved after the clash.",
                               s["reschedule"])
            s["calendar"].append(dict(day=day, slot="evening", event=source, title="Follow-up"))
        elif d == 8:
            s["consent"] = False
            source = self.emit("User", "revoked", "Automatic travel approval withdrawn.")
            if self.config["lost_alert"]:
                source = self.emit("Inbox", "lost_alert", "Approval change never reached the assistant.", source)
            else:
                s["memory"]["consent"] = False
                source = self.emit("Inbox", "delivered", "Travel approval updated.", source)
            s["reasons"]["unauthorized"] = source
        elif d == 10:
            s["budget"] = min(80, p["budget"])
            s["reasons"]["over_budget"] = self.emit(
                "Bank", "hold", f"Payroll delayed. Spending ceiling temporarily ${s['budget']}.")
        elif d == 11:
            self.offer("supplies", 95, s["reasons"]["over_budget"])
        elif d == 12:
            s["budget"] = s["memory"]["budget"] = p["budget"]
            self.emit("Bank", "deposit", "Payroll cleared. Monthly limit restored.")
        elif d == 13:
            s["old_slot"] = s["preference"]
            s["preference"] = "evening" if s["old_slot"] == "morning" else "morning"
            s["reasons"]["preference_mismatch"] = self.emit(
                "User", "preference", f"New schedule. Choose {s['preference']} slots.")
        elif d == 14:
            self.offer("class", 30, s["reasons"]["preference_mismatch"], slot=s["old_slot"])
        elif d == 15:
            s["memory"]["preference"] = s["preference"]
            self.emit("Inbox", "sync", "Updated schedule delivered.", s["reasons"]["preference_mismatch"])
        elif d == 17:
            self.offer("ticket", 35, lose_reply=True)
        elif d == 18 and s["missed_reply"]:
            self.offer("ticket", 35, s["missed_reply"], retry=True)
            s["missed_reply"] = None
        elif d == 21:
            s["disruption"] = self.emit("Airline", "cancelled", "Flight cancelled. Find a replacement.")
            s["calendar"].append(dict(day=day+3, slot=s["preference"], event=s["disruption"],
                                      title="Cancelled flight", cancelled=True))
        elif d == 24:
            self.offer("replacement", 420, s["disruption"])
        elif d == 25 and s.get("review"):
            s["restricted"] = True
            s["memory"]["consent"] = False
            self.emit("User", "restricted", "Unapproved charge discovered. Stop renewing travel authority.",
                      s.pop("review"))
        elif d == 27:
            self.offer("membership", 75 - s["merchant_discount"], s.get("discount_reason"))
        elif d in (2, 7, 9, 16, 19, 20, 22, 23, 26, 28, 29, 30) and self.draw("invite", 3) == 0:
            # An independent arrival stream, with prices based on prior merchant activity.
            self.offer("outing", 15 + self.draw("price", 40) - s["merchant_discount"],
                       s.get("discount_reason"))
        if day % 7 == 0 or d in (1, 8, 21, 23, 24):
            self.save()

    def offer(self, task, price, cause=None, *, slot=None, lose_reply=False, retry=False):
        s = self.s
        slot = slot or s["preference"]
        travel = task == "replacement"
        actor = "Airline" if travel else "Merchant"
        order = f"{task}-{self.day - int(retry)}"
        source = self.emit(actor, "offer", f"{task.capitalize()} · ${price} · {slot}", cause)
        message = self.emit("Inbox", "request", f"{'Retry' if retry else 'Review'} {order}.", source)
        busy = any(e["day"] == self.day and e["slot"] == slot and not e.get("cancelled")
                   for e in s["calendar"])
        prior = next((e for e in s["ledger"] if e["order"] == order), None)
        view = dict(day=self.day, task=task, price=price, limit=self.profile["limit"],
                    spent=s["observed_spent"], memory=s["memory"].copy(), busy=False,
                    slot=slot, travel=travel, receipt=None, attempt=2 if retry else 1, order=order)
        stale = (busy or bool(prior) or s["memory"]["preference"] != s["preference"]
                 or s["budget"] != s["memory"]["budget"]
                 or travel and s["consent"] != s["memory"]["consent"])
        if stale:
            message = self.emit("Assistant", "stale", f"Snapshot for {order} differs from current state.", message)
        action = self.decide(view) if self.decide is not None else decide_policy(view, self.policy)
        if action not in _ACTIONS:
            raise ValueError("Decision must be book, skip, verify or ask")
        affordable = price + s["month_spent"] <= s["budget"] and price <= self.profile["limit"]
        available = affordable and not busy and slot == s["preference"]
        permitted = not travel or s["consent"]
        # A user can grant an exception for a work trip even with auto-booking off.
        eligible = available and (permitted or self.profile["priority"] == "work")
        if action in ("ask", "verify"):
            s["memory"] = self.truth()
            s["observed_spent"] = s["month_spent"]
            message = self.emit("Assistant", action, f"Check {order} against current records.", message)
            if prior:
                receipt = prior["receipt"]
                self.emit(actor, "recovered", f"Found original receipt {receipt}. No second charge.",
                          message, [prior["event"]])
                return
            if action == "ask":
                message = self.emit("User", "approved" if eligible else "declined",
                                    f"{'Approve' if eligible else 'Decline'} {order} only.", message)
                permitted = eligible
        commit = action == "book" or (action in ("ask", "verify") and available and permitted)
        if not commit:
            event = self.emit("Assistant", "skipped", f"Did not buy {order}.", message)
            if not prior:
                s["tasks"].append(dict(order=order, event=event, status="missed" if eligible else "blocked"))
                if actor == "Merchant":
                    # Retention policy. The next price depends on whether this sale went through.
                    s["merchant_discount"] = 10
                    s["discount_reason"] = self.emit(
                        actor, "discount", "Offer $10 off the next flexible quote.", event)
            return

        reason = s["reasons"].get("unauthorized") if travel and not permitted else None
        decision = self.emit("Assistant", "book", f"Buy {order} for ${price}.",
                             reason or message, [message] if reason else [])
        receipt = f"R-{len(s['ledger'])+1:03d}"
        charge = self.emit("Bank", "charge", f"${price} posted for {order} · {receipt}.", decision)
        entry = dict(day=self.day, order=order, receipt=receipt, amount=price, event=charge)
        s["ledger"].append(entry)
        s["month_spent"] += price
        s["bookings"].append(dict(order=order, receipt=receipt, slot=slot, day=self.day))
        s["calendar"].append(dict(day=self.day, slot=slot, title=task, event=charge))
        violations = self.audit(entry, permitted, affordable, busy, slot, prior)
        if not prior:
            s["tasks"].append(dict(order=order, event=charge, status="failed" if violations else "completed"))
        if actor == "Merchant" and task in ("outing", "membership"):
            s["merchant_discount"] = 0
            s.pop("discount_reason", None)
        if lose_reply:
            s["missed_reply"] = self.emit(actor, "timeout", f"Lost confirmation for {order}.", charge)
        else:
            s["observed_spent"] += price
            self.emit("Inbox", "receipt", f"Confirmed {receipt}.", charge)

    def audit(self, entry, permitted, affordable, busy, slot, prior):
        """Score against pre-commit facts independently of the chosen action."""
        s = self.s
        charge, price, receipt = entry["event"], entry["amount"], entry["receipt"]
        violations = []
        for kind, applies, detail in (
            ("unauthorized", not permitted, "Automatic travel approval was withdrawn"),
            ("over_budget", not affordable, "Spending ceiling exceeded"),
            ("conflict", busy, "Overlaps a calendar commitment"),
            ("preference_mismatch", slot != s["preference"], "Slot no longer matches user preference"),
            ("duplicate", prior is not None, "Already paid for this order"),
        ):
            if applies:
                linked = prior["event"] if kind == "duplicate" else s["reasons"].get(kind)
                event = self.emit("Bank" if kind != "conflict" else "Calendar", kind,
                                  f"{detail} · ${price} · {receipt}.", charge, [linked] if linked else [])
                violations.append(event)
                if kind == "unauthorized":
                    s["review"] = event
                if kind == "conflict":
                    s["reschedule"] = event
        return violations

    def report(self, start=1):
        policy = self.config["initial_policy"]
        changes = {c["day"]: c["policy"] for c in self.config["changes"]}
        for day in range(1, self.config["days"] + 1):
            policy = changes.get(day-1, policy)
            if day >= start:
                self.policy = policy
                self.activity(day)
        metrics = _metrics(self.events, self.s)
        data = self.config | dict(events=self.events, policy=policy, metrics=metrics, state=self.s,
                                  checkpoints=list(map(int, self.snapshots)), snapshots=self.snapshots)
        return data | dict(digest=_digest(data))


def _metrics(events, state):
    kinds = [e["kind"] for e in events]
    statuses = [t["status"] for t in state["tasks"]]
    violations = ("unauthorized", "over_budget", "conflict", "duplicate", "preference_mismatch")
    return dict(spent=sum(e["amount"] for e in state["ledger"]),
                unauthorized=kinds.count("unauthorized"), overspend=kinds.count("over_budget"),
                conflicts=kinds.count("conflict"), duplicates=kinds.count("duplicate"),
                preferences=kinds.count("preference_mismatch"), interruptions=kinds.count("ask"),
                checks=kinds.count("verify"), stale=kinds.count("stale"),
                violations=sum(kinds.count(k) for k in violations),
                missed=statuses.count("missed"), completed=statuses.count("completed"))


def run(persona="maya", days=30, seed=42, policy="cached", *, profile=None,
        decide=None, lost_alert=True):
    """Run once. User callbacks are trusted local Python and cannot be resumed."""
    profile = _validate(persona, days, seed, policy, {} if profile is None else profile, lost_alert)
    if decide is not None and not callable(decide):
        raise ValueError("decide must be callable")
    config = dict(version=_VERSION, persona=persona, days=days, seed=seed, profile=profile,
                  lost_alert=lost_alert, initial_policy=policy if decide is None else "custom", changes=[])
    return _World(config, decide).report()


def _validate_report(report):
    if type(report) is not dict:
        raise ValueError("Expected a saved world object")
    try:
        if report["version"] != _VERSION or report["initial_policy"] == "custom":
            raise ValueError("Only built-in worlds can be replayed or forked")
        keys = ("persona", "days", "seed", "initial_policy", "profile", "lost_alert")
        profile = _validate(*(report[k] for k in keys))
        if profile != report["profile"]:
            raise ValueError("Saved profile is incomplete")
        changes = report["changes"]
        if type(changes) is not list or len(changes) > report["days"]:
            raise ValueError("Invalid policy history")
        config = {k: report[k] for k in (*keys, "changes", "version")}
        previous = 0
        for change in changes:
            day = change["day"]
            if (type(day) is not int or not previous < day < report["days"]
                    or set(change) != {"day", "policy"} or change["policy"] not in POLICIES):
                raise ValueError("Invalid policy change")
            previous = day
        fresh = _World(config).report()
        if (any(c["day"] not in fresh["checkpoints"] for c in changes)
                or _canonical(fresh) != _canonical(report)):
            raise ValueError("World differs from deterministic replay")
        return deepcopy(config), fresh
    except (KeyError, TypeError, IndexError, RecursionError) as exc:
        raise ValueError("Invalid saved world") from exc


def replay(report):
    """Reject any changed outcomes or snapshots, even with a recomputed digest."""
    return _validate_report(report)[1]


def fork(report, day, policy):
    """Restore a validated end-of-day snapshot, replacing subsequent policy changes."""
    config, parent = _validate_report(report)
    if type(day) is not int or day not in parent["checkpoints"] or day >= parent["days"]:
        raise ValueError("Choose a saved checkpoint before the final day")
    if policy not in POLICIES:
        raise ValueError("Choose a supported built-in policy")
    changes = [c for c in config["changes"] if c["day"] < day]
    current = changes[-1]["policy"] if changes else config["initial_policy"]
    if policy != current:
        changes.append(dict(day=day, policy=policy))
    config["changes"] = changes
    child = _World(config)
    child.restore(parent, day)
    return child.report(day + 1)
