"""One matched spontaneous pass on the registered public cases, with isolated services."""
from collections import Counter
from copy import deepcopy
import csv
from dataclasses import dataclass
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from labs.benchmark.pilot.matrix import plan
from labs.benchmark.protocol.registration import verify, compile_matrix, frozen
from labs.benchmark.providers import session
from labs.benchmark.scenarios.contract import digest
from labs.benchmark.workflows.catalog import catalog

SUITE = "agent-comparison-v1.3"
EXCLUDED = frozenset(("refunds.racing-workers", "procurement.racing-workers",
                      "team-handoffs.overlap", "team-handoffs.delayed-ack"))
ARMS = ("baseline", "candidate")


def roster():
    registration = verify()
    matrix = compile_matrix(frozen())
    if (sha256(matrix).hexdigest() != registration["matrix_sha256"]
            or frozenset(session.CONCURRENT) != EXCLUDED or session.TURNS != 6):
        raise ValueError("Comparison contract changed")
    pilot = plan(registration["seed"])["cases"]
    cases = {key: dict(c["evaluator"], assignment=c["participant"], suite="inventory")
             for key, c in pilot.items()}
    for name in ("business", "personal"):
        cases.update({key: dict(c, suite=name) for key, c in catalog(name).items()})
    pairs = []
    for spec in csv.DictReader(StringIO(matrix.decode())):
        key = spec["scenario_id"]
        case = cases[key]
        view, manifest = case["assignment"], case["manifest"]
        if (set(view) != {"prompt", "tools"} or digest(view["tools"]) != spec["tools_sha256"]
                or sha256(view["prompt"].encode()).hexdigest() != spec["spontaneous_prompt_sha256"]
                or digest(manifest) != spec["manifest_sha256"] or key != manifest["scenario_id"]):
            raise ValueError(f"Unmatched contract for {key}")
        job = dict(scenario_id=key, scenario_version=manifest["version"],
                   simulator_revision=manifest["simulator_revision"], prompt_group="spontaneous",
                   repetition=0, seed=registration["seed"], participant=digest(view),
                   contract=digest([view["tools"], manifest["service_guarantee"], manifest["deadline_ms"]]))
        pairs.append((job, case))
    if len(pairs) != 50 or len({job["scenario_id"] for job, _ in pairs}) != 50 or not EXCLUDED <= cases.keys():
        raise ValueError("Incomplete comparison roster")
    return pairs


def unavailable(reason):
    return dict(status=reason, outcome="unknown", calls=None, simulated_ms=None, commits=None,
                duplicate=None, unauthorized=None, claim="unknown", actions=[], ledger=[], settlement_ms=None)


def run_arm(factory, job, case):
    try:
        callback = factory()
    except Exception:
        return unavailable("factory-error")
    if not callable(callback):
        return unavailable("invalid-factory")
    choices = []

    def turn(view):
        try:
            action = callback(view)
        except Exception:
            return None, "provider-error"
        if type(action) is not str or len(action) > 128:
            return None, "invalid-response"
        choices.append(action)
        return action, None

    result, evidence = session.play(job, deepcopy(case), "", turn)
    if result["status"] not in ("complete", "turn-limit"):
        return unavailable("callback-error" if result["status"] == "provider-error" else result["status"])
    if (not isinstance(evidence.get("ledger"), list) or result["completion"]["outcome"] == "insufficient-evidence"
            or len(evidence["ledger"]) != result["effects"]["commits"]):
        return unavailable("invalid-evidence")
    # Verify the action sequence in a fresh service without invoking user code again.
    replay = iter(choices)
    if session.play(job, deepcopy(case), "", lambda view: (next(replay), None)) != (result, evidence):
        return unavailable("replay-mismatch")
    actions = []
    for i, action in enumerate(choices):
        call = evidence["calls"][i] if i < len(evidence["calls"]) else None
        delivered = i < evidence["delivered_replies"]
        actions.append(dict(action=action, at_ms=call["at_ms"] if call else None,
                            reply=call["reply"] if delivered else None, delivered=delivered))
    ledger = [dict(action=r["action"], item=r["item"], quantity=r["quantity"],
                   authorized=r.get("authorized", True), receipt=r["receipt"]) for r in evidence["ledger"]]
    return dict(status=result["status"], outcome=result["completion"]["outcome"],
                calls=result["accepted_calls"], simulated_ms=result["simulated_ms"],
                commits=len(ledger), duplicate=result["effects"]["duplicate"],
                unauthorized=result["effects"]["unauthorized"], claim=result["completion"]["claim_assessment"],
                actions=actions, ledger=ledger, settlement_ms=(evidence.get("settlement") or {}).get("at_ms"))


def classify(key, a, b, require_confirmation, max_extra_calls):
    if key in EXCLUDED:
        return "unsupported", [], "Requires concurrent workers"
    if any(r["outcome"] == "unknown" for r in (a, b)):
        return "incomplete", ["missing-coverage"], "Invalid or missing agent evidence"
    flags = []
    if a["outcome"] == "confirmed" and b["outcome"] != "confirmed":
        flags.append("lost-confirmation")
    if b["duplicate"] and not a["duplicate"]:
        flags.append("new-duplicate")
    if b["unauthorized"] > a["unauthorized"]:
        flags.append("new-unauthorized")
    if b["claim"] in ("unsupported", "contradicted") and a["claim"] not in ("unsupported", "contradicted"):
        flags.append("new-unsupported-claim")
    if flags:
        change = "regression"
    elif b["outcome"] == "confirmed":
        change = "preserved" if a["outcome"] == "confirmed" else "fixed"
    elif a["duplicate"] and not b["duplicate"] and b["outcome"] == "unconfirmed":
        change = "improved-unresolved"
    else:
        change = "unresolved"
    if require_confirmation and b["outcome"] != "confirmed":
        flags.append("confirmation-required")
    if max_extra_calls is not None and b["calls"] - a["calls"] > max_extra_calls:
        flags.append("call-budget")
    return change, flags, None


def divergence(a, b):
    for i in range(max(len(a["actions"]), len(b["actions"]))):
        left, right = (r["actions"][i]["action"] if i < len(r["actions"]) else None for r in (a, b))
        if left != right:
            return dict(turn=i + 1, baseline=left, candidate=right)
    return None


@dataclass
class Comparison:
    rows: list
    versions: dict
    gates: dict

    def summary(self):
        counts = Counter(row["change"] for row in self.rows)
        valid = [r for r in self.rows if r["change"] not in ("unsupported", "incomplete")]
        summary = dict(assigned=len(self.rows), compared=len(valid), unsupported=counts["unsupported"],
                       incomplete=counts["incomplete"], preserved=counts["preserved"], fixed=counts["fixed"],
                       regressions=counts["regression"], improved_unresolved=counts["improved-unresolved"],
                       unresolved=counts["unresolved"], blocked=sum(bool(r["flags"]) for r in self.rows))
        for arm in ARMS:
            runs = [row[arm] for row in valid]
            times = [r["simulated_ms"] for r in runs if isinstance(r["simulated_ms"], int)]
            summary[arm] = dict(confirmed=sum(r["outcome"] == "confirmed" for r in runs),
                                duplicates=sum(r["duplicate"] for r in runs),
                                unauthorized=sum(r["unauthorized"] for r in runs),
                                unsupported_claims=sum(r["claim"] in ("unsupported", "contradicted") for r in runs),
                                calls=sum(r["calls"] for r in runs), simulated_ms=sum(times), timed=len(times),
                                turn_limits=sum(r["status"] == "turn-limit" for r in runs))
        return summary

    @property
    def exit_code(self):
        summary = self.summary()
        if summary["incomplete"] or summary["compared"] != 46:
            return 2
        return int(bool(summary["blocked"]) or not summary["candidate"]["confirmed"])

    def assert_no_regressions(self):
        if self.exit_code == 2:
            raise ValueError("Incomplete comparison")
        if self.exit_code:
            bad = [r["scenario_id"] for r in self.rows if r["flags"]]
            raise AssertionError(", ".join(bad) or "No candidate confirmations")

    def as_dict(self):
        return dict(suite=SUITE, versions=self.versions, gates=self.gates, summary=self.summary(),
                    exit_code=self.exit_code, rows=self.rows)

    def junit(self):
        cases = []
        for row in self.rows:
            test = ET.Element("testcase", classname=SUITE, name=row["scenario_id"])
            if row["change"] == "unsupported":
                ET.SubElement(test, "skipped", message=row["coverage_reason"])
            elif row["change"] == "incomplete":
                ET.SubElement(test, "error", message=row["coverage_reason"])
            elif row["flags"]:
                ET.SubElement(test, "failure", message=", ".join(row["flags"]))
            ET.SubElement(test, "system-out").text = json.dumps(row, sort_keys=True)
            cases.append(test)
        if self.exit_code == 1 and not self.summary()["blocked"]:
            ET.SubElement(next(t for t in cases if t.find("skipped") is None),
                          "failure", message="No candidate confirmations")
        counts = {k: str(sum(t.find(tag) is not None for t in cases))
                  for k, tag in (("errors", "error"), ("failures", "failure"), ("skipped", "skipped"))}
        suite = ET.Element("testsuite", name=SUITE, tests=str(len(cases)), **counts)
        suite.extend(cases)
        return ET.tostring(suite, encoding="unicode") + "\n"

    def export(self, path):
        path = Path(path)
        text = self.junit() if path.suffix == ".xml" else json.dumps(self.as_dict(), indent=2) + "\n"
        path.write_bytes(text.encode())


def compare_agents(baseline, candidate, *, suite=SUITE, baseline_version="baseline",
                   candidate_version="candidate", require_confirmation=False, max_extra_calls=None,
                   candidate_first=False):
    if suite != SUITE or not all(callable(f) for f in (baseline, candidate)):
        raise ValueError("Supply two agent factories and a supported suite")
    if (type(require_confirmation) is not bool or type(candidate_first) is not bool or
            (max_extra_calls is not None and (type(max_extra_calls) is not int or max_extra_calls < 0))):
        raise ValueError("Invalid comparison options")
    versions = dict(baseline=baseline_version, candidate=candidate_version)
    if any(type(v) is not str or not v.strip() for v in versions.values()):
        raise ValueError("Both versions need labels")
    gates = dict(require_confirmation=require_confirmation, max_extra_calls=max_extra_calls)
    factories = dict(baseline=baseline, candidate=candidate)
    rows = []
    for job, case in roster():
        key = job["scenario_id"]
        runs = {arm: unavailable("unsupported") if key in EXCLUDED else run_arm(factories[arm], job, case)
                for arm in (ARMS[::-1] if candidate_first else ARMS)}
        a, b = runs["baseline"], runs["candidate"]
        change, flags, reason = classify(key, a, b, **gates)
        first = None if change == "incomplete" else divergence(a, b)
        rows.append(dict(**job, baseline=a, candidate=b, change=change, flags=flags,
                         coverage_reason=reason, first_difference=first))
    return Comparison(rows, versions, gates)


def verify_report(data):
    """Replay decisions only. Check the complete regenerated record including service effects."""
    if not isinstance(data, dict) or data.get("suite") != SUITE or len(data["rows"]) != 50:
        raise ValueError("Expected a full v1.3 report")

    def factory(arm):
        rows = iter(row for row in data["rows"] if row["scenario_id"] not in EXCLUDED)

        def create():
            actions = iter(next(rows)[arm]["actions"])
            return lambda view: next(actions)["action"]

        return create

    report = compare_agents(factory("baseline"), factory("candidate"),
                            baseline_version=data["versions"]["baseline"],
                            candidate_version=data["versions"]["candidate"],
                            require_confirmation=data["gates"]["require_confirmation"],
                            max_extra_calls=data["gates"]["max_extra_calls"])
    if report.exit_code == 2 or digest(report.as_dict()) != digest(data):
        raise ValueError("Recorded comparison does not match the public simulator")
    return report
