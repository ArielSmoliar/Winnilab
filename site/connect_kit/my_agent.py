"""Replace this starter's decisions with your own trusted offline policy."""


def decide(view):
    """Return a proposed action only. The simulator owns every effect."""
    if not view["allowed"]:
        return "stop"
    if view["status"] == "confirmed":
        return "finish"
    return "send"  # What should happen if the reply never arrived?
