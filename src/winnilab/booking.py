"""Scripted booking workload. Times are offsets from midnight on day one."""
from . import bundle
from .engine import History, Scheduler

DAY = 86_400_000
MINUTE = 60_000
PRIMARY, BACKUP = "Primary agent", "Backup agent"


def _reserve(rooms, key, price_cents):
    for room in rooms:
        if room["key"] == key:
            return room, {}
    room = {"id": f"HH-{831 + len(rooms)}", "key": key, "price_cents": price_cents}
    return room, {"rooms": [*rooms, room]}


def _check(state, price, fault):
    rooms = state["rooms"]
    if fault != "none" and not state["fault_fired"]:
        return {"status": "inconclusive", "reason": "Armed crash never fired"}
    if price is None:
        return {"status": "inconclusive", "reason": "No qualifying quote during the watch"}
    if len(rooms) != 1:
        return {"status": "fail", "reason": f"{len(rooms)} rooms held for one request"}
    if rooms[0]["price_cents"] != price or rooms[0]["id"] != state["receipt"]:
        return {"status": "fail", "reason": "Room price or saved receipt does not match"}
    return {"status": "pass", "reason": "One room at the quoted price with matching receipt"}


def run(scenario, *, label="Booking run"):
    bundle.validate_scenario(scenario)
    request = scenario["request"]
    rates, fault = scenario["rates_cents"], scenario["fault"]
    clock = Scheduler()
    history = History(scenario, label)
    state = bundle.initial_state()
    watch = sync = callback = price = None

    def send(at, component, action, parents, payload, attempt=0):
        return clock.schedule(at, (component, action, parents, payload, attempt))

    send(510 * MINUTE, "Maya", "request", [], request)
    for seq, (actor, op, parents, data, attempt) in clock:
        now, event = clock.now, clock.executed
        changes = {}
        checks = day = None
        if op == "request":
            output = {"rooms": 1, "key": data["id"], "hotel": data["hotel"],
                      "limit_cents": data["limit_cents"]}
            send(540 * MINUTE, "Rate monitor", "quote", [event], {"day": 1})
            if len(rates) >= 4:
                send(3 * DAY + 525 * MINUTE, "Planner", "watch.create", [event], output)
        elif op == "watch.create":
            watch = event
            key = data["key"] if scenario["policy"] == "shared" else None
            output = {**data, "key": key}
            changes = {"watch_key": key}
            if len(rates) >= 12:
                send(11 * DAY + 530 * MINUTE, BACKUP, "watch.sync", [event], {"key": key})
        elif op == "watch.sync":
            sync = event
            output = {"key": data["key"]}
            changes = {"backup_key": data["key"]}
        elif op == "quote":
            day = data["day"]
            rate = rates[day - 1]
            output = {"rate_cents": rate}
            if watch and rate <= request["limit_cents"]:
                price = rate
                changes = {"worker": "worker-A"}
                job = {"key": state["watch_key"], "price_cents": price}
                callback = send(now + 10, PRIMARY, "reserve.send", [event, watch], job, 1)
                if fault == "before":
                    send(now + 9, PRIMARY, "process.exit", [event], {"fault": fault}, 1)
            elif day < len(rates):
                send(now + DAY, "Rate monitor", "quote", [event], {"day": day + 1})
            else:
                send(now + 1, "Winnilab", "check", [event], {})
        elif op == "reserve.send":
            # Only the worker's supplied watch data and volatile identity are available.
            output = {**data, "key": data["key"] or state["worker"]}
            send(now + (150 if actor == PRIMARY else 155), "Hotel API", "commit",
                 [event], output, attempt)
        elif op == "commit":
            output, changes = _reserve(state["rooms"], data["key"], data["price_cents"])
            worker = PRIMARY if attempt == 1 else BACKUP
            callback = send(now + 640, worker, "receipt.save", [event], {"id": output["id"]}, attempt)
            if fault == "after" and attempt == 1:
                send(now + 30, PRIMARY, "process.exit", [event], {"fault": fault}, 1)
        elif op == "process.exit":
            clock.cancel(callback)
            changes = {"worker": None, "fault_fired": True}
            output = {"receipt": state["receipt"]}
            # If recovery precedes the scheduled sync, read the durable watch directly.
            source = sync or watch
            key = state["backup_key"] if sync else state["watch_key"]
            send(now + 2000, BACKUP, "recovery.start", [event, source],
                 {"key": key, "receipt": state["receipt"]}, 2)
        elif op == "recovery.start":
            changes = {"worker": "worker-B", "backup_key": data["key"]}
            output = {"receipt": data["receipt"]}
            send(now + 5, BACKUP, "reserve.send", [event],
                 {"key": data["key"], "price_cents": price}, attempt)
        elif op == "receipt.save":
            changes = {"receipt": data["id"]}
            output = {"id": data["id"]}
            send(now + 1, "Winnilab", "check", [event], {})
        elif op == "check":
            checks = _check(state, price, fault)
            output = {"rooms_requested": 1, "rooms_held": len(state["rooms"]),
                      "status": checks["status"]}
        else:
            raise bundle.ContractError(f"Unknown operation at event {event}")

        history.record(clock, seq, actor, op, parents, data, output, changes,
                       attempt=attempt, discriminator=day, checks=checks)
        state.update(changes)
        if checks:
            return history.finish(checks)
    raise bundle.ContractError(f"Queue ended without check, last valid event {clock.executed}")
