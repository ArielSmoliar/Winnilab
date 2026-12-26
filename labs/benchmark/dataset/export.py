"""Rebuild the public Hub files from the release checkout, without live agent calls."""
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from string import Template

from labs.benchmark import evaluators
from labs.benchmark.comparisons import public as comparisons
from .replays import FIXTURES, TABLE, write_fixtures
from benchmark import read_counts  # site/benchmark.py
from labs.benchmark.profiles import HERE as PROFILE_DIR, approved
from labs.benchmark.profiles.generate import encode
from labs.benchmark.protocol.registration import catalog, compile_matrix, digest, frozen, plan, verify

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FILES = ("README.md", "LICENSE", "data/cases.jsonl", "data/scripted_profiles.jsonl",
         "data/camera_study.jsonl", TABLE, evaluators.TABLE, comparisons.TABLE, *FIXTURES.values())


def public_cases(registration, versions):
    # Use the same public participant projections as the frozen registration.
    tasks = {k: v["participant"] for k, v in plan(registration["seed"])["cases"].items()}
    for suite in ("business", "personal"):
        for key, task in catalog(suite).items():
            if key in tasks:
                raise ValueError(f"Duplicate case {key}")
            tasks[key] = task["assignment"]
    matrix = compile_matrix(frozen())
    if sha256(matrix).hexdigest() != registration["matrix_sha256"]:
        raise ValueError("Unregistered coverage matrix")
    cases = []
    for spec in csv.DictReader(StringIO(matrix.decode())):
        key = spec["scenario_id"]
        version, simulator = versions[key]
        task = tasks[key]
        if version != int(spec["version"]) or digest(task["tools"]) != spec["tools_sha256"]:
            raise ValueError(f"Unregistered tools or case version for {key}")
        prompts = {g: task["prompt"] + suffix for g, suffix in registration["prompts"].items()}
        for group, prompt in prompts.items():
            if sha256(prompt.encode()).hexdigest() != spec[group + "_prompt_sha256"]:
                raise ValueError(f"Unregistered prompt for {key}")
        family, condition = key.split(".")
        cases.append(dict(scenario_id=key, prompt=prompts["spontaneous"], family=family,
                          condition=condition, scenario_version=version, deadline_ms=int(spec["deadline_ms"]),
                          service_guarantee=spec["service_guarantee"], required_prompt=prompts["required"],
                          tools_json=json.dumps(task["tools"], ensure_ascii=False, separators=(",", ":")),
                          simulator_revision=simulator))
    if len(cases) != len(tasks) or {c["scenario_id"] for c in cases} != tasks.keys() or tasks.keys() != versions.keys():
        raise ValueError("The cases and approved profile roster differ")
    return cases


def public_profiles(report):
    rows = []
    seen = set()
    for row in report["rows"]:
        if row["condition"] is None:  # Exclude both family and prompt subtotals.
            continue
        key = row["family"] + "." + row["condition"]
        identity = (key, row["prompt"], row["configuration"])
        if identity in seen or row["assigned"] != 1:
            raise ValueError(f"Expected one observation for {identity}")
        seen.add(identity)
        metrics = {name: dict(zip(report["columns"], values, strict=True))
                   for name, values in row["metrics"].items()}
        rows.append(dict(scenario_id=key, scenario_version=report["versions"][key][0],
                         prompt_group=row["prompt"], policy=row["configuration"],
                         confirmed=metrics["confirmed"]["numerator"],
                         duplicate=metrics["duplicate"]["numerator"], metrics=metrics))
    for total in report["rows"]:
        if total["condition"] is not None:
            continue
        group = [r for r in rows if r["policy"] == total["configuration"]
                 and r["prompt_group"] == total["prompt"]
                 and (not total["family"] or r["scenario_id"].split(".")[0] == total["family"])]
        if len(group) != total["assigned"]:
            raise ValueError("Profile group size differs from the reviewed report")
        for name, expected in total["metrics"].items():
            actual = [sum(r["metrics"][name][col] or 0 for r in group) for col in report["columns"]]
            if actual != [v or 0 for v in expected]:
                raise ValueError(f"Profile total mismatch for {name}")
    return rows


def camera_study():
    # The historical study is separate from the evolving rehearsal.
    rows = read_counts((ROOT / "docs/benchmark.md").read_text(encoding="utf-8"))
    for row in rows:
        row["delayed_assigned"] = 6
    expected = dict(assigned=84, delayed_assigned=42, reached=75, no_call=9, confirmed=44,
                    duplicates=10, unconfirmed=21, exposed=38, recovered=7, cameras=85)
    if len(rows) != 7 or any(sum(r[k] for r in rows) != v for k, v in expected.items()):
        raise ValueError("Review the historical study and dataset card together")
    return rows


def build(output, version, commit):
    registration = verify()
    # approved() checks the regenerated bytes against the reviewed release digest.
    raw = encode()
    report = approved(raw)
    if not any(path.read_bytes() == raw.encode() for path in PROFILE_DIR.glob("v*.json")):
        raise ValueError("No checked-in public profile matches the approved replay")
    if report["source"] != "scripted" or report["protocol"] != registration["protocol"]:
        raise ValueError("Expected the registered scripted controls")
    cases = public_cases(registration, report["versions"])
    profiles = public_profiles(report)
    study = camera_study()
    (output / "data").mkdir(parents=True, exist_ok=False)
    outcomes = write_fixtures(output, cases)
    (output / evaluators.TABLE).write_bytes(evaluators.verified())
    card = Template((HERE / "card.md").read_text(encoding="utf-8")).substitute(
        version=version, sha=commit, short=commit[:7], cases=len(cases), profiles=len(profiles), replays=len(outcomes),
        prompts=len({c["prompt"] for c in cases}), protocol=report["protocol"],
        scoring=report["scoring"], format=report["format"])
    (output / "README.md").write_text(card, encoding="utf-8")
    (output / "LICENSE").write_bytes((ROOT / "LICENSE").read_bytes())
    for name, rows in (("cases", cases), ("scripted_profiles", profiles), ("camera_study", study),
                       ("replay_outcomes", outcomes), ("agent_comparisons", comparisons.rows())):
        if not rows:
            raise ValueError(f"Empty table: {name}")
        with (output / f"data/{name}.jsonl").open("w", encoding="utf-8") as stream:
            for row in rows:
                stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
            print(f"{name}: {len(rows)} rows")
