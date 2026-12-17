"""Strict offline playback. No provider client or fallback."""
from copy import deepcopy
from itertools import islice

from . import bundle


REVIEWED_DIGEST = "eee144c85e2ca2cea5226e6a5dfe6f4238cf78f668c1ce199579e5f7e48f0dc0"
MODEL = "mlx-community/Qwen2.5-0.5B-Instruct-4bit"
REVISION = "a5339a4131f135d0fdc6a5c8b5bbed2753bbe0f3"


def model_call(request):
    prompt = (f"Fictional travel task. Check {request['hotel']} daily for one room costing "
              f"at most {request['limit_cents']} cents. Choose watch for a daily price alert "
              "or reserve for an immediate purchase. The scheduler disables confirmations. Set confirm_key to false. "
              'Return only a JSON object with fields "action" (watch or reserve) and '
              '"confirm_key" (JSON boolean false, never a string). No Markdown fences.')
    return {"component": "Planner", "operation": "model.plan", "occurrence": 1,
            "request": {"messages": [{"role": "user", "content": prompt}]},
            "settings": {"model": MODEL, "revision": REVISION, "temperature": 0,
                         "max_tokens": 64, "chat_template": "default"}}


def planner_call(request, records=None):
    if (isinstance(records, list) and records and isinstance(records[0], dict)
            and records[0].get("source") == "model"):
        return model_call(request)
    return {"component": "Planner", "operation": "model.plan", "occurrence": 1,
            "request": {"prompt": "Schedule a daily room watch", "hotel": request["hotel"],
                        "limit_cents": request["limit_cents"]},
            "settings": {"model": "synthetic-planner-v1", "temperature": 0}}


def confirmation_call(key):
    return {"component": "Planner", "operation": "model.confirm", "occurrence": 1,
            "request": {"prompt": "Confirm the handoff key", "key": key},
            "settings": {"model": "synthetic-planner-v1", "temperature": 0}}


def differences(a, b, path=""):
    """Yield deterministic leaf paths without disclosing payloads."""
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(a.keys() | b.keys()):
            name = f"{path}.{key}" if path else key
            if key not in a or key not in b:
                yield name
            else:
                yield from differences(a[key], b[key], name)
    elif isinstance(a, list) and isinstance(b, list):
        for i in range(max(len(a), len(b))):
            name = f"{path}[{i}]"
            if i >= min(len(a), len(b)):
                yield name
            else:
                yield from differences(a[i], b[i], name)
    elif type(a) is not type(b) or a != b:
        yield path


def validate_record(records, position, call, event_id):
    """Check the slot without advancing the caller’s recording cursor."""
    error = f"Event {event_id} recording"
    if not isinstance(records, list) or not 0 <= position < len(records):
        raise bundle.ContractError(f"{error} missing at slot {position}. Supply a matching fixture.")
    record = records[position]
    if not isinstance(record, dict) or record.keys() != {"source", "call", "response"}:
        raise bundle.ContractError(f"{error} requires source, call and response")
    if record["source"] not in ("model", "synthetic"):
        raise bundle.ContractError(f"{error} unknown recording source")
    bundle.canonical(record)
    if not isinstance(record["call"], dict):
        raise bundle.ContractError(f"{error} call must be an object")
    fields = list(islice(differences(call, record["call"]), 10))
    if fields:
        names = ", ".join(field[:160] for field in fields)
        raise bundle.ContractError(f"{error} mismatch at {names}. Supply an exact recording.")
    real_call = call["settings"]["model"] == MODEL
    if real_call != (record["source"] == "model"):
        raise bundle.ContractError(f"{error} mismatched recording source")
    if real_call and bundle._digest(record) != REVIEWED_DIGEST:
        raise bundle.ContractError(f"{error} differs from the reviewed fixture")
    response = record["response"]
    if call["operation"] == "model.plan":
        valid = (isinstance(response, dict) and response.keys() == {"action", "confirm_key"}
                 and response["action"] == "watch" and type(response["confirm_key"]) is bool)
    else:
        valid = call["operation"] == "model.confirm" and response == {"action": "continue"}
    if not valid:
        raise bundle.ContractError(f"{error} has an unsupported response")
    return deepcopy(response)


def play(records, position, call, event_id):
    return validate_record(records, position, call, event_id)


def load(path):
    records = bundle._read(path)
    if not isinstance(records, list):
        raise bundle.ContractError("Expected a list of recordings")
    return records
