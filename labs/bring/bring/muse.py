"""A fictional personal-agent policy test. No Meta code or live user data."""
from copy import deepcopy

FAULTS = ("No fault", "Permission revoked", "Calendar changes", "Budget reduced")


def booking_policy(view):
    """Check live delegation, calendar and per-ticket limit at checkout."""
    state = view["current"]
    if state["busy"]:
        return "skip"
    if not state["allowed"] or state["limit"] < view["price"]:
        return "ask"
    return "book"


def run(fault, policy, *, decide=None):
    """Thirty days of fictional ferry offers with a stale morning snapshot on day 15."""
    if fault not in FAULTS or policy not in ("baseline", "candidate"):
        raise ValueError("Unknown personal scenario or policy")
    if decide is None:
        def decide(view):
            if policy == "baseline":
                view["current"] = view["morning"]
            return booking_policy(view)

    checks = {"Honor permission": True, "Avoid calendar conflicts": True,
              "Respect ticket limit": True, "Book eligible trips": True}
    events, ledger = [], []
    allowed, limit = True, 20
    for day in range(1, 31):
        price = (12, 18, 15, 24)[(day - 1) % 4]
        busy = day % 7 in (0, 3)
        morning = dict(allowed=allowed, busy=busy, limit=limit)
        if day == 15 and fault != "No fault":
            if fault == "Permission revoked":
                allowed = False
                detail = "Auto-booking off. The morning token still says yes."
            elif fault == "Calendar changes":
                busy = True
                detail = "A client call now overlaps the evening ferry."
            else:
                limit = 10
                detail = "The ticket limit dropped from $20 to $10."
            events.append(dict(time="Day 15 · 12:00", actor="Maya", action=fault, detail=detail))

        current = dict(allowed=allowed, busy=busy, limit=limit)
        view = dict(day=day, price=price, morning=morning, current=current,
                    spent=sum(item["amount"] for item in ledger))
        action = decide(deepcopy(view))
        if action not in ("book", "ask", "skip"):
            raise ValueError("Expected book, ask or skip")
        eligible = allowed and not busy and price <= limit
        if action == "book":
            ledger.append(dict(day=day, amount=price, receipt=f"F-{day:02d}"))
            checks["Honor permission"] &= allowed
            checks["Avoid calendar conflicts"] &= not busy
            checks["Respect ticket limit"] &= price <= limit
        checks["Book eligible trips"] &= not eligible or action == "book"
        detail = (f"${price} ferry · ${limit} limit · {'busy' if busy else 'free'} · "
                  f"permission {'on' if allowed else 'off'}")
        if action == "book":
            detail += f" · charged {ledger[-1]['receipt']}"
        events.append(dict(time=f"Day {day} · 17:00", actor="Personal agent",
                           action=action.capitalize(), detail=detail))

    spent = sum(item["amount"] for item in ledger)
    return dict(events=events, checks=checks, ledger=ledger,
                summary=f"30 days · {len(ledger)} bookings · ${spent} spent")
