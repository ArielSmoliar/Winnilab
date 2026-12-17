"""Read the portable release sample from a wheel or source checkout."""
from importlib.resources import files
from pathlib import Path

from . import bundle


def example():
    resource = files("winnilab").joinpath("data", "release.json")
    if not resource.is_file():
        source = Path(__file__).resolve().parents[2]
        if (source / "pyproject.toml").is_file() and Path(__file__).parent.parent.name == "src":
            resource = source / "docs/demos/release.json"
        else:
            raise bundle.ContractError("Missing release.json. Reinstall the complete Winnilab wheel.")
    try:
        with resource.open("rb") as stream:
            data = bundle.decode(stream.read(bundle.MAX_BYTES + 1))
    except OSError as exc:
        raise bundle.ContractError("Cannot read release.json. Check the sample data.") from exc
    run = bundle.validate_bundle(data, execute=True)
    if (run["version"] != 2 or run["lineage"] is not None
            or run["recordings"][0]["source"] != "model"):
        raise bundle.ContractError("The release sample requires an original v2 run with a model recording")
    return run
