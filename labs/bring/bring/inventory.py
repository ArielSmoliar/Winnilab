"""Declarative inventory fixture shared by local HTTP and MCP tools.

Each accepted write commits once, including retries with the same key. A lookup
reads the most recent transaction for that key, including its historical balance.
"""
import json
import re
from copy import deepcopy
from threading import Lock

MAX_COUNT = 2**53 - 1
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}")
_FIELDS = ("key", "item", "quantity", "receipt", "remaining", "status")


def _text(value):
    return type(value) is str and value.isprintable() and value.strip() and len(value) <= 256


def _name(value):
    return type(value) is str and _NAME.fullmatch(value)


def _require_keys(obj, keys, where):
    if type(obj) is not dict or set(obj) != set(keys):
        raise ValueError(f"{where} requires exactly {', '.join(sorted(keys))}")


def _check_tool(name, spec):
    if not _name(name):
        raise ValueError("Tool names must match " + _NAME.pattern)
    _require_keys(spec, ("description", "effect", "args", "reply"), name)
    if not _text(spec["description"]):
        raise ValueError(f"{name}.description needs 1–256 printable characters")
    effect = spec["effect"]
    if effect not in ("debit", "credit", "lookup"):
        raise ValueError(f"{name}.effect must be debit, credit or lookup")
    args = spec["args"]
    roles = ("key",) if effect == "lookup" else ("key", "item", "quantity")
    _require_keys(args, roles, f"{name}.args")
    if not all(map(_name, args.values())) or len(set(args.values())) != len(roles):
        raise ValueError(f"{name}.args needs distinct names matching {_NAME.pattern}")
    reply = spec["reply"]
    if type(reply) is not dict or not 1 <= len(reply) <= 16 or not all(map(_name, reply)):
        raise ValueError(f"{name}.reply needs 1–16 fields matching {_NAME.pattern}")
    if any(source not in _FIELDS for source in reply.values()):
        raise ValueError(f"{name}.reply fields must reference {', '.join(_FIELDS)}")
    if "status" in reply and reply["status"] != "status":
        raise ValueError(f"{name}.reply.status is reserved for status")


def _check_config(config, fault):
    _require_keys(config, ("state", "tools"), "Service")
    state, tools = config["state"], config["tools"]
    if type(state) is not dict or not 1 <= len(state) <= 256:
        raise ValueError("state needs 1–256 inventory items")
    for item, count in state.items():
        if not _text(item) or type(count) is not int or not 0 <= count <= MAX_COUNT:
            raise ValueError("state requires printable item names and nonnegative safe integer counts")
    if type(tools) is not dict or not 1 <= len(tools) <= 64:
        raise ValueError("tools needs 1–64 tool definitions")
    for name, spec in tools.items():
        _check_tool(name, spec)
    if fault is None:
        return
    _require_keys(fault, ("operation", "attempt", "kind"), "Fault")
    op, attempt, kind = fault["operation"], fault["attempt"], fault["kind"]
    if not _name(op) or op not in tools:
        raise ValueError("Fault operation must name a configured tool")
    if type(attempt) is not int or not 1 <= attempt <= 10_000:
        raise ValueError("Fault attempt must be an integer from 1 to 10000")
    required = "stale_read" if tools[op]["effect"] == "lookup" else "lost_reply"
    if kind != required:
        raise ValueError(f"Fault on {op} must use {required}")


class Inventory:
    """One isolated service instance per run. Only validated calls consume attempts."""

    def __init__(self, config, fault=None):
        _check_config(config, fault)
        self._state = config["state"].copy()
        self._tools = deepcopy(config["tools"])
        self._fault = deepcopy(fault)
        self._lock = Lock()
        self._attempts = dict.fromkeys(self._tools, 0)
        self._ledger = []
        self._events = []
        self._fired = False

    def tools(self):
        fields = {
            "key": {"type": "string", "minLength": 1, "maxLength": 256},
            "item": {"type": "string", "enum": list(self._state)},
            "quantity": {"type": "integer", "minimum": 1, "maximum": MAX_COUNT},
        }
        result = []
        for name, spec in self._tools.items():
            properties = {alias: deepcopy(fields[role]) for role, alias in spec["args"].items()}
            schema = dict(type="object", properties=properties, required=list(properties),
                          additionalProperties=False)
            result.append(dict(name=name, description=spec["description"], inputSchema=schema))
        return result

    def snapshot(self):
        with self._lock:
            return deepcopy(dict(state=self._state, ledger=self._ledger, events=self._events,
                                 fired=self._fired))

    def _checkpoint(self):
        """Include dispatch counters without changing the public M12 snapshot."""
        with self._lock:
            return deepcopy(dict(state=self._state, ledger=self._ledger, events=self._events,
                                 attempts=self._attempts, fired=self._fired))

    def _restore(self, checkpoint):
        """Restore an internal checkpoint after full replay validation in bring.forking."""
        data = deepcopy(checkpoint)
        with self._lock:
            self._state = data["state"]
            self._ledger = data["ledger"]
            self._events = data["events"]
            self._attempts = data["attempts"]
            self._fired = data["fired"]

    def invoke(self, name, args):
        if not _name(name) or name not in self._tools:
            raise ValueError("Use a configured tool name")
        aliases = self._tools[name]["args"]
        _require_keys(args, aliases.values(), name)
        request = {role: args[alias] for role, alias in aliases.items()}
        if not _text(request["key"]):
            raise ValueError(f"{aliases['key']} needs 1–256 printable characters")
        if "item" in request:
            if not _text(request["item"]) or request["item"] not in self._state:
                raise ValueError(f"{aliases['item']} must name an inventory item")
            if type(request["quantity"]) is not int or not 1 <= request["quantity"] <= MAX_COUNT:
                raise ValueError(f"{aliases['quantity']} must be a positive safe integer")
        with self._lock:
            return self._dispatch(name, request)

    def _dispatch(self, name, request):
        spec = self._tools[name]
        self._attempts[name] += 1
        attempt = self._attempts[name]
        fault = self._fault
        hit = fault and (fault["operation"], fault["attempt"]) == (name, attempt)

        def record(kind, detail):
            self._events.append(dict(id=f"E-{len(self._events) + 1}", kind=kind,
                                     operation=name, attempt=attempt, detail=detail))

        record("request", f"Key {request['key']}")
        if spec["effect"] == "lookup":
            rows = (r for r in reversed(self._ledger) if r["key"] == request["key"])
            row = next(rows, None)
            if hit and row:
                self._fired = True
                record("stale_read", f"Read the version before {row['receipt']}")
                row = next(rows, None)
            if row:
                data = dict(row, status="found")
                record("lookup", f"Found {row['receipt']}")
            else:
                data = dict(request, status="missing")
                record("lookup", "No matching transaction")
        else:
            item, qty = request["item"], request["quantity"]
            before = self._state[item]
            after = before + (qty if spec["effect"] == "credit" else -qty)
            if not 0 <= after <= MAX_COUNT:
                data = dict(request, status="declined", remaining=before)
                record("decline", f"Cannot {spec['effect']} {qty} of {item} at balance {before}")
            else:
                receipt = f"R-{len(self._ledger) + 1}"
                row = dict(request, operation=name, receipt=receipt, remaining=after)
                self._ledger.append(row)
                self._state[item] = after
                record("commit", f"{receipt} · {item} stock changed from {before} to {after}")
                if hit:
                    self._fired = True
                    record("lost_reply", f"Confirmation for {receipt} was lost")
                    record("timeout", "Caller received no confirmation")
                    return {"status": "timeout"}
                data = dict(row, status="committed")

        reply = {alias: data.get(source) for alias, source in spec["reply"].items()}
        record("reply", json.dumps(reply, sort_keys=True, ensure_ascii=False))
        return reply


class ConflictingInventory(Inventory):
    """Arm one stale read only after a checkout has committed and timed out."""

    def _dispatch(self, name, request):
        # Inventory invokes this under its lock. Lookups before checkout must not
        # consume the fault, even if the MCP process restarts between calls.
        reply = super()._dispatch(name, request)
        if name == "checkout" and reply == {"status": "timeout"}:
            self._fault = dict(kind="stale_read", operation="find_order",
                               attempt=self._attempts["find_order"] + 1)
        return reply
