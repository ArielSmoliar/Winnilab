"""Data-only run contracts for scripted (v1) and recorded (v2) bookings."""
from hashlib import sha256
import json
from pathlib import Path
import re

MAX_BYTES = 16 * 1024 * 1024
MAX_EVENTS = 10_000
MAX_INTEGER = 2**53 - 1
MAX_DEPTH = 32
COMPONENTS = {"engine": "1", "booking": "1"}
RECORDED_COMPONENTS = {"engine": "2", "booking": "2", "recording": "1"}
PROVENANCE = {"computed", "recorded", "inherited"}


class ContractError(ValueError):
    """Invalid, incomplete or unsupported input."""


def _require(condition, message):
    if not condition:
        raise ContractError(message)


def _validate_json(value, depth=0):
    _require(depth <= MAX_DEPTH, "JSON nesting exceeds 32 levels")
    if isinstance(value, dict):
        for key, item in value.items():
            _require(isinstance(key, str), "JSON keys must be strings")
            _validate_json(key, depth + 1)
            _validate_json(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _validate_json(item, depth + 1)
    elif isinstance(value, str):
        _require(not re.search(r"[\ud800-\udfff]", value), "Invalid Unicode surrogate")
    elif type(value) is int:
        _require(abs(value) <= MAX_INTEGER, "Integer outside safe range")
    elif value is not None and type(value) is not bool:
        raise ContractError("Only integer numbers and JSON data are supported")


def canonical(value):
    """Return the exact UTF-8 bytes used for hashing and writing."""
    _validate_json(value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def _unique(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, f"Duplicate field {key[:80]!r}")
        result[key] = value
    return result


def _bad_number(_):
    raise ContractError("Only integer numbers are allowed")


def decode(raw):
    _require(isinstance(raw, bytes) and len(raw) <= MAX_BYTES, "Expected at most 16 MiB")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                           parse_float=_bad_number, parse_constant=_bad_number)
    except ContractError:
        raise
    except (ValueError, RecursionError) as exc:
        raise ContractError(f"Invalid JSON: {exc}") from exc
    _validate_json(value)
    return value


def _read(path):
    try:
        with Path(path).open("rb") as stream:
            return decode(stream.read(MAX_BYTES + 1))
    except OSError as exc:
        raise ContractError(f"Cannot read {path}: {exc.strerror}") from exc


def _fields(obj, path, names):
    _require(isinstance(obj, dict), f"{path}: expected object")
    diff = set(names.split()) ^ obj.keys()
    if diff:
        raise ContractError(f"{path}: missing or unexpected field {min(diff)[:80]!r}")


def _string(value, path):
    _require(isinstance(value, str) and 0 < len(value.strip()) <= len(value) <= 256,
             f"{path}: expected nonempty text up to 256 characters")


def _number(value, path, minimum=0):
    _require(type(value) is int and minimum <= value <= MAX_INTEGER,
             f"{path}: expected safe integer >= {minimum}")


def _version(obj, path, supported=(1,)):
    _require(isinstance(obj, dict), f"{path}: expected object")
    v = obj.get("version")
    _require(type(v) is int and v in supported, f"{path}.version: unsupported version")


def validate_scenario(s):
    _version(s, "scenario")
    _fields(s, "scenario", "version id request rates_cents policy fault seed")
    _string(s["id"], "scenario.id")
    req = s["request"]
    _fields(req, "request", "id hotel limit_cents")
    _string(req["id"], "request.id")
    _string(req["hotel"], "request.hotel")
    _number(req["limit_cents"], "request.limit_cents", 1)
    rates = s["rates_cents"]
    _require(isinstance(rates, list) and 1 <= len(rates) <= MAX_EVENTS,
             "rates_cents: expected 1 to 10000 daily prices")
    for i, price in enumerate(rates):
        _number(price, f"rates_cents[{i}]", 1)
    _require(s["policy"] in ("local", "shared"), "policy: expected local or shared")
    _require(s["fault"] in ("none", "before", "after"), "fault: expected none, before or after")
    _number(s["seed"], "seed")
    return s


def load_scenario(path):
    return validate_scenario(_read(path))


def initial_state():
    return {"watch_key": None, "backup_key": None, "rooms": [], "receipt": None,
            "fault_fired": False, "worker": None}


def _state_fields(state, path, *, partial=False):
    _require(isinstance(state, dict), f"{path}: expected state object")
    if partial:
        _require(state.keys() <= initial_state().keys(), f"{path}: unknown state field")
    else:
        _fields(state, path, "watch_key backup_key rooms receipt fault_fired worker")
    for key in ("watch_key", "backup_key", "worker", "receipt"):
        if state.get(key) is not None:
            _string(state[key], f"{path}.{key}")
    if "fault_fired" in state:
        _require(type(state["fault_fired"]) is bool, f"{path}.fault_fired: expected boolean")
    if "rooms" in state:
        rooms = state["rooms"]
        _require(isinstance(rooms, list), f"{path}.rooms: expected array")
        ids, keys = set(), set()
        for room in rooms:
            _fields(room, "room", "id key price_cents")
            _string(room["id"], "room.id")
            _string(room["key"], "room.key")
            _number(room["price_cents"], "room.price_cents", 1)
            _require(room["id"] not in ids and room["key"] not in keys, "Duplicate room ID or key")
            ids.add(room["id"])
            keys.add(room["key"])


def _events(rows, request_id):
    _require(isinstance(rows, list) and 1 <= len(rows) <= MAX_EVENTS,
             "events: expected 1 to 10000 events")
    logical, sequences = set(), set()
    previous = (-1, -1)
    for i, e in enumerate(rows, 1):
        p = f"events[{i-1}]"
        _fields(e, p, "id at_ms seq logical_id intent_id parents component operation attempt "
                      "input output changes provenance")
        for k in ("id", "at_ms", "seq", "attempt"):
            _number(e[k], f"{p}.{k}")
        _require(e["id"] == i, f"{p}.id: expected {i}")
        order = (e["at_ms"], e["seq"])
        _require(order > previous and e["seq"] not in sequences, f"{p}: invalid event order or seq")
        previous = order
        sequences.add(e["seq"])
        for k in ("logical_id", "component", "operation", "provenance"):
            _string(e[k], f"{p}.{k}")
        _require(e["intent_id"] == request_id, f"{p}.intent_id: unknown request")
        _require(e["logical_id"] not in logical, f"{p}.logical_id: duplicate")
        logical.add(e["logical_id"])
        parents = e["parents"]
        _require(isinstance(parents, list) and
                 all(type(x) is int and 1 <= x < i for x in parents)
                 and len(set(parents)) == len(parents), f"{p}.parents: invalid causal reference")
        _require(e["provenance"] in PROVENANCE, f"{p}.provenance: unknown source")
        for k in ("input", "output"):
            _require(isinstance(e[k], dict), f"{p}.{k}: expected object")
        _state_fields(e["changes"], f"{p}.changes", partial=True)


def _digest(value):
    return sha256(canonical(value)).hexdigest()


def behavior_digest(bundle):
    # Ordered top-level replacements plus the initial state encode every resulting state.
    return _digest({"initial_state": bundle["initial_state"], "checks": bundle["checks"],
                    "events": [{k: v for k, v in e.items() if k != "provenance"}
                               for e in bundle["events"]]})


def integrity_digest(bundle):
    return _digest({k: v for k, v in bundle.items() if k != "integrity_digest"})


def compatible(bundle):
    return bundle["components"] == (RECORDED_COMPONENTS if bundle["version"] == 2 else COMPONENTS)


def _validate_outcome(b):
    # A digest alone does not establish that a history actually reached its check.
    status = b["checks"]["status"]
    last = b["events"][-1]
    if status == "inconclusive" and last["operation"] != "check":
        return  # A structural sample or interrupted trace.
    _require(last["operation"] == "check" and last["output"].get("status") == status,
             "Expected a terminal check with matching status")
    state = b["initial_state"].copy()
    for event in b["events"]:
        state.update(event["changes"])
    rooms = state["rooms"]
    held = last["output"].get("rooms_held")
    _require(type(held) is int and held == len(rooms), "Check disagrees with hotel ledger")
    if status != "inconclusive":
        _require(state["fault_fired"] == (b["scenario"]["fault"] != "none"),
                 "Fault activation disagrees with scenario")
    if status == "pass":
        _require(len(rooms) == 1 and state["receipt"] == rooms[0]["id"]
                 and rooms[0]["price_cents"] <= b["scenario"]["request"]["limit_cents"],
                 "Pass requires one qualifying reservation and its saved receipt")


def validate_bundle(b, *, execute=False):
    _version(b, "bundle", (1, 2))
    _fields(b, "bundle", "version label components scenario initial_state events checks "
                         "checkpoint recordings lineage behavior_digest integrity_digest")
    _require(len(canonical(b)) <= MAX_BYTES, "Bundle exceeds 16 MiB")
    _string(b["label"], "label")
    _require(isinstance(b["components"], dict) and b["components"], "Invalid components")
    for name, version in b["components"].items():
        _string(name, "component name")
        _string(version, f"components.{name}")
    validate_scenario(b["scenario"])
    _state_fields(b["initial_state"], "initial_state")
    _events(b["events"], b["scenario"]["request"]["id"])
    checks = b["checks"]
    _fields(checks, "checks", "status reason")
    _require(checks["status"] in ("pass", "fail", "inconclusive"), "Invalid checks.status")
    _string(checks["reason"], "checks.reason")
    if b["version"] == 1:
        for field, empty in (("checkpoint", None), ("lineage", None), ("recordings", [])):
            _require(b[field] == empty, f"{field}: unsupported in version 1")
    _require(b["integrity_digest"] == integrity_digest(b), "Bundle integrity_digest mismatch")
    _require(b["behavior_digest"] == behavior_digest(b), "Bundle behavior_digest mismatch")
    if b["version"] == 2:
        from .checkpoint import validate
        validate(b)
    _validate_outcome(b)
    if execute and not compatible(b):
        raise ContractError("Component version mismatch: inspect only")
    return b


def envelope(scenario, events, checks, *, label="Booking run", recordings=None,
             checkpoint=None, lineage=None):
    """Unsigned bundle, with fixed-size digest slots for incremental accounting."""
    recorded = recordings is not None
    return {"version": 2 if recorded else 1, "label": label,
            "components": dict(RECORDED_COMPONENTS if recorded else COMPONENTS),
            "scenario": scenario, "initial_state": initial_state(), "events": events,
            "checks": checks, "checkpoint": checkpoint, "lineage": lineage,
            "recordings": recordings if recorded else [],
            "behavior_digest": "0" * 64, "integrity_digest": "0" * 64}


def make_bundle(scenario, events, checks, **options):
    b = envelope(scenario, events, checks, **options)
    b["behavior_digest"] = behavior_digest(b)
    b["integrity_digest"] = integrity_digest(b)
    return validate_bundle(b)


def load_bundle(path, *, execute=False):
    return validate_bundle(_read(path), execute=execute)
