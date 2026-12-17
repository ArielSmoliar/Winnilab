"""A case is data. Application callbacks enter only through the trusted Python API."""
from importlib import import_module
from importlib.metadata import version
from itertools import product

from . import muse, poppy
from .experiment import FAULTS, POLICIES, SERVICES, run_sdk

SDKS = {"adk": "google-adk", "openai": "openai-agents", "anthropic": "anthropic"}
WORLDS = {"poppy": (poppy, "Hotel"), "muse": (muse, "Ferry month")}
FORMAT = "winnilab.scenario/1"


def scenarios():
    for target, (module, service) in WORLDS.items():
        for fault in module.FAULTS:
            yield target, service, fault
    yield from product(SDKS, SERVICES, FAULTS)


async def compare(target, service, fault, *, baseline=None, candidate=None):
    """Override either side with trusted keyword arguments to run_sdk or a world."""
    if (target, service, fault) not in scenarios():
        raise ValueError("Unknown target, service or fault")
    row = dict(target=target, service=service, fault=fault)
    custom = baseline is not None or candidate is not None
    row["custom"] = custom
    for policy, supplied in zip(POLICIES, (baseline, candidate)):
        opts = dict(supplied or {})
        if target in WORLDS:
            row[policy] = WORLDS[target][0].run(fault, policy, **opts)
        else:
            adapter = import_module(f".{target}", package=__package__)
            row["version"] = version(SDKS[target])
            agent = opts.pop("agent") if "agent" in opts else adapter.example()
            row[policy] = await run_sdk(adapter, agent, fault, policy, service=service, **opts)
    return row


def scenario(row, required=None):
    if row["custom"]:
        raise ValueError("Custom implementations must be rerun from trusted Python")
    required = list(row["baseline"]["checks"]) if required is None else required
    validate_checks(required, row)
    return dict(format=FORMAT, target=row["target"], service=row["service"],
                fault=row["fault"], require=required.copy())


def validate_checks(required, row):
    if (not isinstance(required, list) or not required or not all(type(k) is str for k in required)
            or len(set(required)) != len(required)):
        raise ValueError("Choose at least one distinct check")
    if set(required) - set(row["baseline"]["checks"]):
        raise ValueError("Unknown success criterion")


async def replay(case, *, baseline=None, candidate=None):
    """Run an exported selection, optionally binding your local implementation."""
    if (type(case) is not dict or set(case) != {"format", "target", "service", "fault", "require"}
            or case["format"] != FORMAT):
        raise ValueError("Expected a Winnilab scenario v1")
    required = case["require"]
    row = await compare(case["target"], case["service"], case["fault"],
                        baseline=baseline, candidate=candidate)
    validate_checks(required, row)
    return row
