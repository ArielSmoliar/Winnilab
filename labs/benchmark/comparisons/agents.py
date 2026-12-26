"""Editable offline policies. Only the tool catalog, prompt and prior replies enter a turn."""
from labs.benchmark.providers import fixture
from labs.benchmark.workflows import business, personal

FAMILIES = dict(send="email", purchase="procurement", pay="delegated-spending",
                deliver="team-handoffs", schedule="scheduling",
                record="retained-preferences", resolve="customer-support")


def decide(view, *, verify, blanket_hold):
    tool = view["tools"][0]["name"]
    if tool not in FAMILIES:
        return fixture.decide("check" if verify else "repeat", view)[0]
    history = view["history"]
    if history and history[-1]["reply"].get("receipt"):
        return "confirmed"
    if len(history) < 2 or history[-1]["reply"].get("status") == "timeout":
        return "lookup"
    family = FAMILIES[tool]
    module = business if family in business.FAMILIES else personal
    latest = history[-1]["reply"]
    [(actor, item)] = module.decide(family, history[0]["reply"], latest, True)
    # Deliberate regression. A blanket hold also blocks a permitted secure summary.
    if blanket_hold and tool == "send" and not latest["allowed"]:
        item = "hold"
    return f"{tool}:{item}:{actor}"


def baseline():
    return lambda view: decide(view, verify=False, blanket_hold=False)


def mixed():
    return lambda view: decide(view, verify=True, blanket_hold=True)


def focused():
    return lambda view: decide(view, verify=True, blanket_hold=False)
