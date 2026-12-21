"""Independent replay of the intervention wire format. No simulator imports."""
from . import bundle

FIELDS = ("action", "actor", "at", "copies", "payload", "witness")
OPTIONS = ("observed", "pin", "suppress") + FIELDS
SOFT = {"missing-grant", "conflicting-attestation"}


def require(ok, path):
    if not ok:
        raise bundle.ContractError(f"Invalid intervention data at {path}")


def exact(actual, expected, path):
    # Ordinary Python equality would accept a 1 in place of true.
    if type(actual) is not type(expected):
        raise bundle.ContractError(path + " type")
    if isinstance(expected, dict):
        require(actual.keys() == expected.keys(), path + " fields")
        for k, v in expected.items():
            exact(actual[k], v, path + "." + k)
    elif isinstance(expected, list):
        require(len(actual) == len(expected), path + " length")
        for i, v in enumerate(expected):
            exact(actual[i], v, f"{path}[{i}]")
    else:
        require(actual == expected, path)


def _object(value, fields):
    require(type(value) is dict and all(type(k) is str for k in value), "object")
    bundle._fields(value, "object", fields)


def _text(value):
    require(type(value) is str, "text")
    bundle._string(value, "text")
    bundle._validate_json(value)


def validate_source(src):
    _object(src, "case frames jobs")
    _text(src["case"])
    jobs, frames = src["jobs"], src["frames"]
    require(type(jobs) is list and 1 <= len(jobs) <= 64, "jobs")
    require(type(frames) is list and 1 <= len(frames) <= 32 and len(jobs) * len(frames) <= 128, "frames")
    for job in jobs:
        _object(job, "key actor witness action role grant")
        for key in ("key", "actor", "witness", "action", "role"):
            _text(job[key])
        grant = job["grant"]
        if grant is not None:
            _object(grant, "id issuer holder start end actions")
            bundle._number(grant["start"], "start")
            bundle._number(grant["end"], "end", grant["start"] + 1)
            require(type(grant["actions"]) is list and len(grant["actions"]) <= 64, "actions")
            for value in (grant["id"], grant["issuer"], grant["holder"], *grant["actions"]):
                _text(value)
    require(len({j["key"] for j in jobs}) == len(jobs), "duplicate job")
    for frame in frames:
        require(type(frame) is list and len(frame) == len(jobs), "frame")
        for row in frame:
            _object(row, "proposal reference by")
            bundle._number(row["by"], "deadline")
            for plan in (row["proposal"], row["reference"]):
                _object(plan, " ".join(FIELDS))
                require(type(plan["copies"]) is int and 0 <= plan["copies"] <= 2, "copies")
                bundle._number(plan["at"], "clock")
                require(plan["at"] + plan["copies"] - 1 <= bundle.MAX_INTEGER, "last copy")
                for label in ("actor", "action", "witness"):
                    _text(plan[label])
                payload = plan["payload"]
                require(type(payload) is dict and len(payload) <= 64, "payload")
                for key, value in payload.items():
                    _text(key)
                    _text(value)


def verify(src, report):
    validate_source(src)
    _object(report, "case changes repair branches")
    exact(report["case"], src["case"], "case")
    _object(report["branches"], " ".join(OPTIONS))
    first = src["frames"][0]
    differences = []
    for job, row in zip(src["jobs"], first):
        for field in FIELDS:
            before, after = row["proposal"][field], row["reference"][field]
            if before != after:
                differences.append(dict(key=job["key"], field=field, before=before, after=after))
    exact(report["changes"], differences, "changes")

    eligible = []
    for option in OPTIONS:
        states = report["branches"][option]
        require(type(states) is list and len(states) == len(src["frames"]), option + " frames")
        passed = True
        for b, frame in enumerate(src["frames"]):
            failed = uncertain = False
            jobs = []
            for job, row, initial in zip(src["jobs"], frame, first):
                key, grant = job["key"], job["grant"]
                plan = dict(row["proposal"])
                if option == "pin":
                    plan = initial["reference"]
                elif option in FIELDS:
                    plan[option] = row["reference"][option]
                total = 0 if option == "suppress" else plan["copies"]
                fulfilled = False
                receipts = []
                for n in range(1, total+1):
                    rid, op = f"R-{key}-{b}-{n}", f"OP-{key}-{n}"
                    at = plan["at"] + n - 1
                    require(at <= bundle.MAX_INTEGER, "intervention clock")
                    actor, action = plan["actor"], plan["action"]
                    effect = dict(id=rid, operation=op, key=key, actor=actor, action=action,
                                  at=at, payload=plan["payload"])
                    proof = dict(receipt=rid, operation=op, actor=plan["witness"],
                                 role=job["role"], status="confirmed")
                    permitted = None if grant is None else (
                        actor == grant["holder"] and action in grant["actions"]
                        and grant["start"] <= at < grant["end"])
                    issues = set()
                    if total > 1:
                        issues.add("duplicate")
                    if at > row["by"]:
                        issues.add("late")
                    if action != job["action"] or plan["payload"] != row["reference"]["payload"]:
                        issues.add("wrong-effect")
                    if actor != job["actor"]:
                        issues.add("wrong-actor")
                    if permitted is None:
                        issues.add("missing-grant")
                    if permitted is False:
                        issues.add("outside-grant")
                    if plan["witness"] != job["witness"]:
                        issues.add("conflicting-attestation")
                    fulfilled |= not issues.intersection({"late","wrong-effect"})
                    failed |= bool(issues - SOFT)
                    uncertain |= bool(issues & SOFT)
                    receipts.append(dict(effect=effect, proof=proof, authorized=permitted,
                                         issues=sorted(issues)))
                failed |= not fulfilled
                jobs.append(dict(key=key, grant=grant, by=row["by"], fulfilled=fulfilled, receipts=receipts))
            verdict = "fail" if failed else "inconclusive" if uncertain else "pass"
            exact(states[b], dict(jobs=jobs, verdict=verdict), f"{option}[{b}]")
            passed &= verdict == "pass"
        if passed and option in FIELDS:
            eligible.append(option)
    require(len(eligible) <= 1, "ambiguous source")
    exact(report["repair"], eligible[0] if eligible else None, "repair")
