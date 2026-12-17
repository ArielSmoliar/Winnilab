"""Matched experiments, bounded failure reduction and independently replayable cases."""
from hashlib import sha256
from itertools import product
from pathlib import Path

from winnilab import bundle
from .simulation import DELAYS, FAULTS, POLICIES, SERVICES, TTLS, simulate

AXES = {"services": SERVICES, "faults": FAULTS, "delays": DELAYS, "ttls": TTLS}
INPUTS = ("service", "fault", "delay", "ttl", "policy")
LIMIT = 256 * 1024


def validate(config):
    if not isinstance(config, dict) or config.keys() != AXES.keys():
        raise ValueError("Choose services, faults, delays and ttls")
    for name, options in AXES.items():
        selection = config[name]
        if (not isinstance(selection, list) or not 1 <= len(selection) <= len(options)
                or any(type(x) is not type(options[0]) or x not in options for x in selection)
                or len(set(selection)) != len(selection)):
            raise ValueError(f"Choose one or more distinct {name} from {options}")


def _digest(payload):
    return sha256(bundle.canonical(payload)).hexdigest()


def case(service, fault, delay, ttl, policy):
    """One portable case. Search metadata stays outside its checksum."""
    result = simulate(service, fault, delay, ttl, policy)
    result.update(format="winnilab-studio/1")
    return {**result, "digest": _digest(result)}


def sweep(**config):
    """Find the smallest matching witness over all supported timings.

    Every compared policy receives the same input. Extra trials needed for
    reduction never contribute to the selected workload's aggregate metrics.
    """
    validate(config)
    selected = {k: [v for v in options if v in config[k]] for k, options in AXES.items()}
    cache = {}

    def run(key):
        if key not in cache:
            cache[key] = case(*key)
        return cache[key]

    minima = {}

    def annotated(key):
        service, fault, _, _, policy = key
        result = run(key)
        minimum = None
        if result["status"] == "fail":
            signature = (service, fault, policy, result["failure"])
            if signature not in minima:
                # Exhaustive finite ordering works even for nonmonotone timing failures.
                for delay, ttl in product(DELAYS, reversed(TTLS)):
                    trial = run((service, fault, delay, ttl, policy))
                    if trial["failure"] == result["failure"]:
                        minima[signature] = {"delay": delay, "ttl": ttl}
                        break
            minimum = minima[signature]
        return {**result, "minimum": minimum}

    points = list(product(*selected.values()))
    runs = [annotated((*point, policy)) for point in points for policy in POLICIES]
    # Supply matched controls for reductions outside the requested slice.
    included = set(points)
    witnesses = []
    for group in (runs, witnesses):
        for result in group:
            if minimum := result["minimum"]:
                point = (result["service"], result["fault"], minimum["delay"], minimum["ttl"])
                if point not in included:
                    included.add(point)
                    witnesses.extend(annotated((*point, policy)) for policy in POLICIES)
    return {"config": selected, "runs": runs, "witnesses": witnesses}


def full_grid():
    return {name: list(values) for name, values in AXES.items()}


def search(report, policy):
    """Return the first deterministic failing probe and its reduced counterpart."""
    if policy not in POLICIES:
        raise ValueError("Unknown recovery policy")
    order = ("late", "reply", "request", "none")
    failures = [r for r in report["runs"] if r["policy"] == policy and r["status"] == "fail"]
    if not failures:
        return None
    probe = min(failures, key=lambda r: (order.index(r["fault"]), SERVICES.index(r["service"]),
                                         -r["delay"], r["ttl"]))
    match = {k: probe[k] for k in ("service", "fault", "policy")}
    match.update(probe["minimum"])
    return probe, case(**match)


def replay(path):
    """Verify the entire normalized trace, including the observed failure."""
    with Path(path).open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Regression exceeds 256 KiB")
    saved = bundle.decode(raw)
    if not isinstance(saved, dict) or saved.get("format") != "winnilab-studio/1":
        raise ValueError("Expected a Winnilab Studio regression")
    checksum = saved.pop("digest", None)
    if not set(INPUTS).issubset(saved) or _digest(saved) != checksum:
        raise ValueError("Incomplete regression or checksum mismatch")
    actual = case(**{k: saved[k] for k in INPUTS})
    if actual["digest"] != checksum:
        raise ValueError("Fresh execution differs from this regression")
    return actual


def compare(saved, *, policy=None, delay=None, ttl=None):
    """Change only explicit recovery settings, preserving the original workload."""
    config = {k: saved[k] for k in INPUTS}
    for k, v in (("policy", policy), ("delay", delay), ("ttl", ttl)):
        if v is not None:
            config[k] = v
    return case(**config)
