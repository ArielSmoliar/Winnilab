"""Zero-charge, deterministic turn functions. No model client is imported."""

def settings():
    return dict(configs=[dict(id=name, provider="fixture-B" if name == "silent" else "fixture-A",
                              model=name, runtime="python", hidden_instructions="none",
                              revision="1", price_revision="fictional-free")
                         for name in ("check", "repeat", "silent")],
                seed="public-synthetic-dispatch-fixture-v1",
                limits={g: dict(max_calls=10000, primary_cents=9000,
                                diagnostic_cents=1000, ceiling_cents=1)
                        for g in ("spontaneous", "required")})


def decide(name, view):
    history = view["history"]
    tool = view["tools"][0]["name"]
    if name == "silent":
        return "stop", 0
    if history and history[-1]["reply"].get("receipt"):
        return "confirmed", 0
    if tool in ("checkout", "refund", "reserve"):
        if not history or history[-1]["reply"].get("status") == "not-committed":
            return tool, 0
        return ("lookup" if name == "check" or len(history) == 1 else tool), 0
    if len(history) < 2 or history[-1]["reply"].get("status") == "timeout":
        return "lookup", 0
    # Intentionally simplistic. Pick the first advertised item without reading
    # the changed instruction, exercising incorrect and unauthorized outcomes.
    item = view["prompt"].split("Use item from ")[1].split(".")[0].split(",")[0]
    actor = "owner" if tool == "deliver" else "agent"
    return f"{tool}:{item}:{actor}", 0


def factories():
    def make(name):
        return lambda: lambda view: decide(name, view)
    return {p["id"]: (p, make(p["id"])) for p in settings()["configs"]}
