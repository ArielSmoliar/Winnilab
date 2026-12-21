"""Allocate paid shift time once. All values are illustrative USD microdollars."""
from collections import Counter
from datetime import date
import re

from ..calibration import skill

RATES = {"general_hour", "specialist_hour", "supervision_hour", "qa_per_case",
         "tool_call", "model_call", "setup", "operating"}
MICROS_PER_CENT = 10_000


def validate(prices):
    if (set(prices) != {"currency", "revision", "as_of", "cents"}
            or prices["currency"] != "USD" or not re.fullmatch(r"[a-z0-9.-]{1,64}", prices["revision"])
            or date.fromisoformat(prices["as_of"]).isoformat() != prices["as_of"]
            or set(prices["cents"]) != RATES):
        raise ValueError("expected dated USD prices")
    for price in prices["cents"].values():
        if price is not None and (type(price) is not int or not 0 <= price <= 10**10):
            raise ValueError("expected nonnegative integer cents or null")


def unit_costs(total, assigned, durable):
    if not 0 <= durable <= assigned:
        raise ValueError("impossible resolution count")
    return dict(total=total,
                per_assigned=total / assigned if assigned and total is not None else None,
                per_durable=total / durable if durable and total is not None else None)


def bill(traces, skills, prices, durable):
    """Pay active and idle minutes at their respective rates, never twice."""
    validate(prices)
    if not traces or len({r["mode"] for r in traces}) != 1:
        raise ValueError("expected one nonempty operating mode")
    ai = traces[0]["mode"] != "human-only"
    rates = prices["cents"]
    lines = {}

    def charge(name, count, rate, divisor=1):
        price = rates[rate]
        # An unused service has no cost even if its price is unknown.
        if count == 0:
            amount = 0
        elif price is None:
            amount = None
        else:
            amount = (count * price * MICROS_PER_CENT + divisor // 2) // divisor
        lines[name] = dict(units=count, rate=rate, cost_usd_micros=amount)

    booked = {pool: Counter() for pool in skills}
    for trace in traces:
        pool = skill(trace["world"]["condition"])
        work = trace["minutes"]
        if any(type(value) is not int or value < 0 for value in work.values()):
            raise ValueError("expected nonnegative integer labor minutes")
        if pool not in booked:
            if any(work.values()):
                raise ValueError(f"missing {pool} pool for booked labor")
            continue
        booked[pool].update(work)

    for pool, data in skills.items():
        minutes = booked[pool]
        paid = round(data["staffed_hours"] * 60)
        if minutes.total() != data["busy_minutes"] or minutes.total() > paid:
            raise ValueError("booked labor differs from queue records")
        minutes["idle"] = paid - minutes.total()
        for kind, value in minutes.items():
            rate = "supervision_hour" if kind == "supervision" else pool + "_hour"
            charge(pool + "." + kind, value, rate, 60)

    tools = sum(e["kind"] in ("policy-lookup", "lookup", "proposal", "handoff")
                or (e["kind"] == "committed" and e["actor"] != "merchant")
                for t in traces for e in t["events"])
    charge("tools", tools, "tool_call")
    charge("model", len(traces) if ai else 0, "model_call")
    charge("quality_assurance", len(traces), "qa_per_case")
    charge("setup", int(ai), "setup")
    charge("operating", int(ai), "operating")

    known = [item["cost_usd_micros"] for item in lines.values() if item["cost_usd_micros"] is not None]
    missing = [key for key, item in lines.items() if item["cost_usd_micros"] is None]
    return dict(basis="estimated" if not missing else "unknown", lines=lines,
                known_subtotal=sum(known), missing=missing,
                **unit_costs(None if missing else sum(known), len(traces), durable))


def break_even(human, candidate):
    """Maximum integer price per model call for parity on cost per durable fix."""
    cost = candidate["cost_usd_micros"]
    reference = human["cost_usd_micros"]["total"]
    calls = cost["lines"]["model"]["units"]
    if not calls or not human["durable"] or not candidate["durable"] or reference is None:
        return None
    if set(cost["missing"]) - {"model"}:
        return None
    fixed = cost["known_subtotal"] - (cost["lines"]["model"]["cost_usd_micros"] or 0)
    allowance = reference * candidate["durable"] - fixed * human["durable"]
    return dict(possible=allowance >= 0,
                max_usd_micros_per_call=allowance // (human["durable"] * calls) if allowance >= 0 else None)
