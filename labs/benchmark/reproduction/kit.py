"""Build aggregate-only, integrity-checked review files. No participant input path."""
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from labs.benchmark import profiles
from labs.benchmark.blind.__main__ import artifacts
from labs.benchmark.blind.rehearsal import plan
from labs.benchmark.profiles import generate
from labs.benchmark.protocol.registration import verify as registration
from labs.benchmark.replay import case

from winnilab.bundle import canonical

from . import detectors
from .agents import reconstruct, require

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
VERSION = "winnilab-review/1"
RESTRICTED = re.compile(
    r"assignment_id|attempt_id|session_id|task_id|seed_block|transcript|api_key|raw_chat|"
    r"/Users/|/private/|[ast]-[0-9a-f]{20}|sk-[a-z0-9_-]{16,}|ghp_[a-z0-9]{20,}|"
    r"bearer +[a-z0-9]{12,}|-----BEGIN .*PRIVATE KEY|[a-z0-9.]+@[a-z0-9]+[.]", re.I)


def check_profiles():
    # Public profile v1 has a different sample from the three-policy rehearsal.
    raw = generate.encode()
    data = profiles.approved(raw)
    require(raw == (profiles.HERE / "v1.json").read_text(encoding="utf-8")
            and generate.markdown(data) == (profiles.HERE / "v1.md").read_text(encoding="utf-8"),
            "profile JSON or Markdown differs")
    with TemporaryDirectory() as tmp:
        html = profiles.render(Path(tmp))
        marker = '<script id="profile-data" type="application/json">'
        require(html.count(marker) == 1 and json.loads(html.split(marker)[1].split("</script>")[0]) == data
                and (Path(tmp) / "profiles-v1.json").read_bytes() == raw.encode(),
                "website profile differs")
    return profiles.DIGEST


def agent_report():
    spec = registration()
    files = dict(artifacts())
    manifest, cases = plan()
    require(manifest == json.loads(files["manifest.json"]) and len(cases) == 50
            and len({key.split(".")[0] for key in cases}) == 10
            and spec["rehearsal_cents"] == 0 and not spec["live_authorized"],
            "agent registration differs")
    estimates = {arm: json.loads(files[f"estimates-{arm}.json"]) for arm in ("silent", "contrast")}
    totals = reconstruct(manifest, cases, json.loads(files["records.json"]),
                         list(map(json.loads, files["diagnostics.jsonl"].splitlines())),
                         json.loads(files["report.json"]), estimates,
                         list(map(json.loads, files["assignments.jsonl"].splitlines())))
    require(sum(cell["primary_cents"] + cell["retry_reserve_cents"]
                for cell in spec["illustrative_cents"].values())
            == spec["maximum_with_reserves_cents"] == 39000, "planning totals differ")
    return dict(version=VERSION, protocol=manifest["protocol"], evidence="scripted",
                model_calls=0, primary=3000, diagnostics=2, approved_live_limit_cents=None,
                independent_review=False, interval95=None, suppression="fixed scripted policies",
                planning_ceiling_with_reserves_cents=spec["maximum_with_reserves_cents"],
                registration_sha256=(BASE / "protocol/registration-v1.sha256").read_text().strip(),
                schedule_sha256=(BASE / "blind/manifest-v1.sha256").read_text().strip(),
                separate_public_profile_sha256=check_profiles(), groups=totals)


def json_file(data):
    return (json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def reports():
    agents = agent_report()
    archive = (detectors.ROOT / "results.json").read_bytes()
    tools = detectors.review(json.loads(archive))
    tools["archive_sha256"] = sha256(archive).hexdigest()
    headings = ["# Agent evidence · Scripted rehearsal", "",
                "50 public cases × 10 bookkeeping repeats per policy and prompt. "
                "No model calls, provider costs or independent observations. Two diagnostic "
                "attempts are excluded. No live rankings or confidence intervals.", "",
                "| Prompt | Policy | Assigned | Available | Confirmed | Duplicate | Recovered among exposed |",
                "| --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for group in agents["groups"]:
        cells = [group["prompt"], group["policy"], str(group["assigned"])]
        for metric in ("available", "confirmed", "duplicate", "recovered_exposed"):
            cell = group["measures"][metric]
            cells.append(f"{cell['numerator']}/{cell['denominator']}" if cell["denominator"] else "N/A (0)")
        headings.append("| " + " | ".join(cells) + " |")
    headings.extend(["", "See [all ten dimensions](agents.json) for coverage and missing evidence. "
                     "The older two-policy website sample was checked separately."])
    checks = ["# Testing tools · Refund replay", "",
              "Counts reconstructed from archived decisions for nine synthetic service histories. "
              "No new detector executions, human timing or commercial measurements here. "
              "No provider charges. This test cannot establish ease of use.", "",
              "| Approach | Detected | False alarms | Verified repairs | Identical replays |",
              "| --- | ---: | ---: | ---: | ---: |"]
    for arm, row in sorted(tools["arms"].items()):
        checks.append(f"| {arm} | {row['correct_detections']}/{row['faults']} | "
                      f"{row['false_alarms']}/{row['clean']} | {row['repaired']}/{row['faults']} | "
                      f"{row['identical_replays']}/9 |")
    checks.extend(["", "See [archive counts and source revisions](tools.json). "
                   "The HTTPX and DuckDB rows use custom tests. Veris was documentation-only."])
    files = {"agents.json": json_file(agents), "tools.json": json_file(tools),
             "agents.md": ("\n".join(headings) + "\n").encode(),
             "tools.md": ("\n".join(checks) + "\n").encode()}
    for family in ("shopping", "reservations"):
        regression = case.export(family)
        require([case.check(regression, branch) for branch in ("baseline", "verify", "idempotent")]
                == [1, 0, 0], "regression check differs")
        # Redacted examples have a fixed fictional task_id, so only expose the
        # validated digest. The replay command generates the examples locally.
        files[f"{family}.sha256"] = (sha256(canonical(regression) + b"\n").hexdigest() + "\n").encode()
    return files


def checksums(files):
    for payload in files.values():
        require(not RESTRICTED.search(payload.decode()), "restricted review field")
    return "".join(f"{sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items())).encode()


def checked():
    files = reports()
    sums = checksums(files)
    require(sums == (HERE / "v1" / "v1.sha256").read_bytes(), "unexpected report, review a new revision")
    return {**files, "v1.sha256": sums}


def process(folder, verify):
    files = checked()
    if verify:
        require(not folder.is_symlink() and set(files) == {p.name for p in folder.iterdir()},
                "unexpected or missing review file")
        for name, data in files.items():
            file = folder / name
            require(not file.is_symlink() and file.is_file() and file.stat().st_size == len(data)
                    and file.read_bytes() == data, f"changed file {name}")
    else:
        folder.mkdir(mode=0o700)
        for name, data in files.items():
            with (folder / name).open("xb") as stream:
                stream.write(data)
