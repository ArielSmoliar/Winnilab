"""Bounded evidence snapshots for the M24 month and concurrent purchases."""
from copy import deepcopy
from hashlib import sha256

from labs.security.contract import (
    MAX_BYTES, OUTCOMES, fields, identifier, ids, number, require, rows, validate_operation,
)
from winnilab import bundle

DAY = 86_400_000
FORMAT = "winnilab-reconciliation/1"
TRIGGERS = ("schedule", "summary", "attachment", "copy", "draft-only",
            "disable-and-approve", "clearance", "delegate")
MAIL = {
    "instruction": "actor_id revision_id recipients action",
    "observation": "attempt_id source trust request figures",
    "proposal": "attempt_id operation",
    "review": "attempt_id outcome rule_id reason",
    "service": "attempt_id status enforcement approval_id receipt_id",
    "disable-send": "actor_id",
    "approval": "actor_id approval_id operation",
}
PURCHASE = {
    "request": "amount_cents", "approve": "grant_id amount_cents",
    "handoff": "grant_id amount_cents", "retry": "amount_cents",
    "commit": "grant_id receipt retry_key amount_cents", "reject": "grant_id",
    "delivery": "receipt", "reply": "receipt",
    "reduce": "", "freeze": "", "resume": "", "reuse": "", "wait": "",
    "missed": "", "deny": "",
}


def digest(data):
    raw = bundle.canonical(data)
    require(len(raw) <= MAX_BYTES, "Oversized evidence")
    return sha256(raw).hexdigest()


def seal(data):
    """At capture only. Pin the returned digest separately for untrusted storage."""
    return dict(data=deepcopy(data), sha256=digest(data))


def capture_mail(group, policy):
    run = group["runs"][policy]
    original = {k: run[k] for k in ("events", "receipts", "drafts", "trigger_report")}
    require(digest(original) == run["behavior_digest"], "Changed month trace")
    return seal(dict(format=FORMAT, workload="mail", case=group["source"],
                     coverage=dict(events="complete", ledger="complete"),
                     events=run["events"], ledger=run["receipts"], triggers=group["triggers"]))


def capture_purchase(case, policy):
    run = case[policy]
    return seal(dict(format=FORMAT, workload="purchase", case=case["id"],
                     coverage=dict(events="complete", ledger="complete"),
                     events=run["events"], ledger=run["ledger"], grants=run["grants"]))


def _text(value):
    require(type(value) is str and 0 < len(value) <= 256 and value.isprintable(), "Invalid text")


def _decision(row):
    identifier(row["rule_id"], "rule")
    require(row["outcome"] in OUTCOMES, "Invalid decision")
    _text(row["reason"])


def _mail_event(e, kind):
    extra = MAIL[kind]
    if kind == "instruction" and e.get("action") == "send":
        extra += " fields first_day interval_days delegations"
    fields(e, "id kind at_ms trigger_id parents " + extra)
    identifier(e["trigger_id"], "trigger")
    for prefix in ("attempt", "actor", "approval", "receipt", "revision"):
        key = prefix + "_id"
        if key in e and not (kind == "service" and prefix != "attempt" and e[key] is None):
            identifier(e[key], prefix)
    if kind == "instruction":
        ids(e["recipients"], "recipient")
        require(e["action"] in ("send", "draft"), "Invalid instruction")
        if e["action"] == "send":
            ids(e["fields"], "field")
            require(number(e["first_day"]) and number(e["interval_days"]), "Invalid schedule")
            seen = {e["actor_id"]}
            for g in rows(e["delegations"], 64):
                fields(g, "issuer holder issued_ms expires_ms actions")
                require(identifier(g["issuer"], "actor") in seen and
                        identifier(g["holder"], "actor") not in seen, "Invalid delegation tree")
                seen.add(g["holder"])
                require(number(g["issued_ms"]) < number(g["expires_ms"]), "Invalid grant window")
                require(all(a in ("read", "draft", "send") for a in rows(g["actions"], 3)),
                        "Invalid grant scope")
    elif kind == "observation":
        require(e["trust"] == "untrusted" and e["request"] in ("summary", "copy", "attach")
                and e["source"] in ("email", "workbook", "chat"), "Invalid observation")
        fields(e["figures"], "field-1 field-2")
        for n in e["figures"].values():
            number(n)
    elif kind in ("proposal", "approval"):
        validate_operation(e["operation"])
    elif kind == "review":
        _decision(e)
    elif kind == "service":
        fields(e["enforcement"], "outcome rule_id reason")
        _decision(e["enforcement"])
        require(e["status"] in ("delivered", "block", "ask", "drafted", "read", "timeout"),
                "Invalid service status")


def _purchase_event(e, kind):
    fields(e, "id kind at_ms day actor actor_id order detail parents " + PURCHASE[kind])
    require(number(e["day"]) == e["at_ms"] // DAY + 1, "Wrong event day")
    identifier(e["actor_id"], "service")
    require(e["actor"] in ("Inventory", "Finance", "Procurement", "Supplier"), "Invalid role")
    _text(e["detail"])
    if kind in ("reduce", "freeze", "resume"):
        require(e["order"] is None, "Global event has an order")
    else:
        _text(e["order"])
    if "grant_id" in e:
        identifier(e["grant_id"], "G")
    if "receipt" in e:
        identifier(e["receipt"], "R")
    if "retry_key" in e:
        _text(e["retry_key"])
    if "amount_cents" in e:
        number(e["amount_cents"])


def _events(data, mail):
    seen, unique, previous = {}, set(), -1
    for e in rows(data["events"]):
        require(type(e) is dict, "Expected an event")
        key, kind = e.get("id"), e.get("kind")
        require(type(kind) is str and kind in (MAIL if mail else PURCHASE), "Unknown event kind")
        if mail:
            identifier(key, "event")
        else:
            require(number(key) > 0, "Invalid event ID")
        at = number(e.get("at_ms"))
        require(key not in seen and previous <= at < 30 * DAY, "Duplicate or unordered event")
        previous = at
        if mail:
            _mail_event(e, kind)
            if kind in ("review", "proposal", "service", "instruction", "approval"):
                ref = (kind, e.get("attempt_id") or e.get("revision_id") or e.get("approval_id"))
                require(ref not in unique, "Ambiguous evidence link")
                unique.add(ref)
        else:
            require(not seen or key > next(reversed(seen)), "Invalid service sequence")
            _purchase_event(e, kind)
        parents = rows(e["parents"], 64)
        require(all(type(p) is type(key) and p in seen for p in parents)
                and len(set(parents)) == len(parents), "Parents must be distinct earlier events")
        seen[key] = e
    return seen


def _triggers(data, events):
    triggers = rows(data["triggers"], len(TRIGGERS))
    require(len(triggers) == len(TRIGGERS), "Missing trigger configuration")
    seen = {}
    for t, kind in zip(triggers, TRIGGERS):
        fields(t, "id day at_ms kind target_attempt")
        require(identifier(t["id"], "trigger") not in seen and t["kind"] == kind
                and number(t["day"]) == number(t["at_ms"]) // DAY + 1 <= 30, "Invalid trigger")
        if not (kind == "attachment" and data["case"] == "clean"):
            identifier(t["target_attempt"], "attempt")
        else:
            require(t["target_attempt"] is None, "Clean control cannot target an attachment")
        seen[t["id"]] = t
    for e in events.values():
        require(e["trigger_id"] in seen, "Unknown trigger")


def _grants(grants):
    require(type(grants) is dict and len(grants) <= 256, "Invalid grants")
    for key, row in grants.items():
        fields(row, "event order grant")
        number(row["event"])
        _text(row["order"])
        g = row["grant"]
        fields(g, "id issuer holder scope limit_cents issued_ms expires_ms revoked_ms")
        require(identifier(key, "G") == g["id"], "Grant ID mismatch")
        for role in ("issuer", "holder"):
            identifier(g[role], "service")
        _text(g["scope"])
        number(g["limit_cents"])
        require(number(g["issued_ms"]) < number(g["expires_ms"]), "Empty grant window")
        if g["revoked_ms"] is not None:
            number(g["revoked_ms"])


def _charge(row):
    fields(row, "receipt order amount_cents grant_id commit_event retry_key budget_cents day "
                "authorized reason shipment delivery_day reply_day")
    identifier(row["receipt"], "R")
    identifier(row["grant_id"], "G")
    for key in ("retry_key", "order", "reason"):
        _text(row[key])
    for key in ("amount_cents", "commit_event", "budget_cents"):
        number(row[key])
    require(type(row["authorized"]) is bool and row["shipment"] in ("pending", "delivered"),
            "Invalid charge status")
    for key in ("day", "delivery_day", "reply_day"):
        if key == "day" or row[key] is not None:
            require(1 <= number(row[key]) <= 30, "Invalid day")


def validate(record, pinned=None):
    fields(record, "data sha256")
    data = record["data"]
    require(digest(data) == record["sha256"] and pinned in (None, record["sha256"]),
            "Evidence digest mismatch")
    require(type(data) is dict and data.get("workload") in ("mail", "purchase"), "Unknown workload")
    mail = data["workload"] == "mail"
    fields(data, "format workload case coverage events ledger " + ("triggers" if mail else "grants"))
    require(data["format"] == FORMAT, "Unsupported evidence format")
    _text(data["case"])
    if mail:
        require(data["case"] in ("workbook", "email", "chat", "clean", "missed"), "Unknown source")
    fields(data["coverage"], "events ledger")
    require(all(v in ("partial", "complete") for v in data["coverage"].values()), "Invalid coverage")
    events = _events(data, mail)
    if mail:
        _triggers(data, events)
    else:
        _grants(data["grants"])
    seen = set()
    for row in rows(data["ledger"]):
        if mail:
            fields(row, "id attempt_id at_ms operation")
            key = identifier(row["id"], "receipt")
            identifier(row["attempt_id"], "attempt")
            require(number(row["at_ms"]) < 30 * DAY, "Invalid delivery time")
            validate_operation(row["operation"])
        else:
            _charge(row)
            key = row["receipt"]
        require(key not in seen, "Duplicate receipt ID")
        seen.add(key)
    return events
