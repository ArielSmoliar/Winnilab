"""Compare three ways of observing the same synthetic personal world."""
from hashlib import sha256
from itertools import product
from pathlib import Path

from winnilab import bundle
from .simulation import CAPS, GUARDS, MODES, PEOPLE, REVOKES, SIGNALS, simulate

FORMAT = "winnilab-world/1"
LIMIT = 256 * 1024
OPTIONS = dict(person=PEOPLE, cap=CAPS, revoke=REVOKES, guard=GUARDS, signal=SIGNALS)
DEFAULT = dict(person="maya", cap=30, revoke=15, guard="token", signal="delivered")
# A different action can change a receipt, never the offers or the user's calendar.
EXOGENOUS = ("day", "offer_id", "service", "title", "price", "calendar", "busy",
             "permission", "morning_busy", "morning_permission", "change")


def validate(config):
    if not isinstance(config, dict) or config.keys() != OPTIONS.keys():
        raise ValueError("Choose a person, cap, revocation day, guard and signal")
    for name, values in OPTIONS.items():
        value = config[name]
        if type(value) is not type(values[0]) or value not in values:
            raise ValueError(f"Invalid {name}. Choose from {values}")


def settings():
    for values in product(*OPTIONS.values()):
        yield dict(zip(OPTIONS, values))


def digest(data):
    return sha256(bundle.canonical(data)).hexdigest()


def month(**config):
    validate(config)
    runs = {mode: simulate(**config, mode=mode) for mode in MODES}
    baseline = runs["detailed"]["days"]
    if [d["day"] for d in baseline] != list(range(1, 31)):
        raise ValueError("Expected September 1 through 30")
    for run in runs.values():
        changes = []
        for actual, reference in zip(run["days"], baseline, strict=True):
            if any(actual[field] != reference[field] for field in EXOGENOUS):
                raise ValueError("The three modes must see the same external workload")
            if actual["decision"] != reference["decision"]:
                changes.append(actual["day"])
        run["differences"] = changes
    report = dict(format=FORMAT, config=config, runs=runs)
    return {**report, "digest": digest(report)}


def replay(path):
    """Check the full trace against an independent execution of the bounded inputs."""
    with Path(path).open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Month exceeds 256 KiB")
    report = bundle.decode(raw)
    if not isinstance(report, dict) or report.get("format") != FORMAT:
        raise ValueError("Expected a Living Worlds month")
    expected = report.pop("digest", None)
    if digest(report) != expected:
        raise ValueError("Month checksum mismatch")
    config = report.get("config")
    validate(config)
    result = month(**config)
    if result["digest"] != expected:
        raise ValueError("Fresh execution differs from the saved month")
    return result
