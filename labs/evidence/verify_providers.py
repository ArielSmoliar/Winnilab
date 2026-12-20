"""Optional SDK compatibility check using only the committed fictional fixtures."""
import json
from importlib.metadata import version
from pathlib import Path
import sys

from evidence_lab.incident import read
from evidence_lab.studio import import_incident

HERE = Path(__file__).resolve().parent / "examples"


def offline(event, args):
    if event.startswith(("socket.", "subprocess.")):
        raise RuntimeError("SDK compatibility check must stay offline")


def main():
    sys.addaudithook(offline)
    from langsmith.types.run import Run
    from langfuse.api.core.pydantic_utilities import parse_obj_as
    from langfuse.api.observations.types.observations_v2response import ObservationsV2Response

    ledger = read(HERE / "studio/ledger.json")
    expected = read(HERE / "providers/report.json")
    for name in ("langsmith", "langfuse"):
        export = read(HERE / "providers" / f"{name}.json")
        if name == "langsmith":
            export["runs"] = [Run.model_validate(row).model_dump(mode="json", exclude_unset=True)
                              for row in export["runs"]]
        else:
            page = {k: export[k] for k in ("data", "meta")}
            parsed = parse_obj_as(ObservationsV2Response, page)
            export.update(json.loads(parsed.json()))
        if import_incident(export, ledger, provider=name) != expected:
            raise SystemExit("The SDK round trip changed the operation")
        print(name, version(name), "matched the reviewed report")


if __name__ == "__main__":
    main()
