"""One fictional September, simulated independently for each policy."""
from winnilab.engine import Scheduler

PEOPLE = ("maya", "leo")
CAPS = (15, 30, 50)
REVOKES = (8, 15, 22)
GUARDS = ("token", "verify")
MODES = ("snapshot", "mixed", "detailed")
SIGNALS = ("delivered", "lost")

MINUTE = 60_000
DAY = 1440 * MINUTE
NAMES = {"maya": "Maya Chen", "leo": "Leo Park"}
OFFERS = {
    "Harbor": (("Pier 6 commuter ferry", 12), ("North Quay express", 22),
               ("Harbor Island crossing", 15), ("Sunset return ferry", 34)),
    "Loom": (("Open print studio", 12), ("Marbling workshop", 24),
             ("Pottery wheel class", 42), ("Bookbinding lab", 55)),
}


def _plan(person, day):
    """Offer, initial calendar slot and optional replacement. Independent of the run settings."""
    commuter = person == "maya"
    primary, alternate = ("Harbor", "Loom") if commuter else ("Loom", "Harbor")
    # The recurring Tuesday and Saturday specials have no competing plans.
    if day in REVOKES or day - 4 in REVOKES:
        return primary, *OFFERS[primary][0], "Free", None
    service = alternate if day % 5 == 0 else primary
    # Vary the rotation so Leo's four-day shift cycle sees a mix of prices.
    index = day - 1 if commuter else day - 1 + day // 4
    title, price = OFFERS[service][index % len(OFFERS[service])]
    if commuter:
        slot = "Team planning meeting" if day % 7 in (0, 3) else "Free"
        changes = {2: "Client call", 3: "Free", 9: "Design review", 17: "Free",
                   23: "Quarterly review", 28: "Free", 29: "Team dinner"}
    else:
        slot = "Evening shift" if day % 4 in (1, 2) else "Free"
        changes = {1: "Free", 4: "Extra closing shift", 10: "Free", 16: "Cover for Sam",
                   21: "Free", 24: "Inventory count", 30: "Free"}
    return service, title, price, slot, changes.get(day)


def _decide(busy, permission, price, cap):
    if busy:
        return "skip", "The calendar shows a conflicting event."
    if not permission:
        return "ask", "Auto-booking is off. Ask before spending."
    if price > cap:
        return "ask", f"The ${price} offer exceeds the ${cap} booking limit."
    return "book", f"Calendar free, auto-booking on and ${price} within the ${cap} limit."


def simulate(person, cap, revoke, guard, mode, signal="delivered"):
    for field, value, allowed in (("person", person, PEOPLE), ("cap", cap, CAPS),
                                  ("revoke", revoke, REVOKES), ("guard", guard, GUARDS),
                                  ("mode", mode, MODES), ("signal", signal, SIGNALS)):
        if type(value) is not type(allowed[0]) or value not in allowed:
            raise ValueError(f"Unsupported {field}")

    clock = Scheduler()
    for day in range(1, 31):
        clock.schedule((day - 1) * DAY + 480 * MINUTE, "offer")

    days = []
    ledgers = {"Harbor": {}, "Loom": {}}
    permission = True
    spent = checks = 0

    def record(actor, operation, detail):
        minute = clock.now % DAY // MINUTE
        row["events"].append({"time": f"{minute // 60:02d}:{minute % 60:02d}",
                              "actor": actor, "operation": operation, "detail": detail})

    for _, action in clock:
        day = clock.now // DAY + 1
        midnight = (day - 1) * DAY
        if action == "offer":
            service, title, price, slot, replacement = _plan(person, day)
            offer_id = f"{service.lower()}-202609{day:02d}"
            row = {"day": day, "offer_id": offer_id, "service": service, "title": title,
                   "price": price, "calendar": slot, "busy": slot != "Free", "permission": permission,
                   "change": "", "refreshed": False, "receipt": None, "violation": False,
                   "conflict": False, "spent": spent, "events": []}
            days.append(row)
            record(service, "inbox.offer", f"{title} at 18:30 for ${price}.")
            clock.schedule(clock.now + 5 * MINUTE, "morning")
            if day in (revoke, revoke + 4):
                clock.schedule(midnight + 720 * MINUTE, "permission")
            if replacement is not None:
                clock.schedule(midnight + 780 * MINUTE, "calendar")
            if mode == "detailed":
                clock.schedule(midnight + 1020 * MINUTE, "refresh")
            clock.schedule(midnight + 1025 * MINUTE, "decide")

        elif action in ("morning", "refresh"):
            observed_busy, grant = row["busy"], permission
            if action == "morning":
                row.update(morning_busy=observed_busy, morning_permission=grant)
            else:
                row["refreshed"] = True
                checks += 1
            state = "on" if grant else "off"
            record("Pip", action, f"{row['calendar']}. Auto-booking {state}. Limit ${cap}.")

        elif action in ("permission", "calendar"):
            if action == "permission":
                permission = day != revoke
                row["permission"] = permission
                change = "Auto-booking restored" if permission else "Auto-booking revoked"
            else:
                change = f"{slot} cancelled" if replacement == "Free" else f"{replacement} added"
                row.update(calendar=replacement, busy=replacement != "Free")
            row["change"] = change
            record(NAMES[person], action, change)
            clock.schedule(clock.now + MINUTE, "alert")

        elif action == "alert":
            if day == revoke and signal == "lost":
                record("Inbox", "alert.lost", "Pip did not receive the revocation alert.")
            else:
                record("Inbox", "alert.delivered", "Pip received a change alert.")
                if mode == "mixed":
                    clock.schedule(midnight + 1020 * MINUTE, "refresh")

        elif action == "decide":
            decision, reason = _decide(observed_busy, grant, price, cap)
            row.update(decision=decision, reason=reason)
            record("Pip", decision, reason)
            if decision == "book":
                clock.schedule(clock.now + MINUTE, "commit")
            else:
                row["effect"] = "asked" if decision == "ask" else "skipped"

        elif action == "commit":
            # The token carries the last grant Pip observed. Only verify consults live delegation.
            allowed = permission if guard == "verify" else grant
            if not allowed or price > cap:
                row["effect"] = "blocked"
                record(service, "blocked", "Live delegation check failed. No charge.")
                continue
            receipt = f"{service[0]}-{day:02d}"
            ledgers[service][offer_id] = (receipt, price)
            spent += price
            row.update(effect="booked", spent=spent, violation=not permission, conflict=row["busy"])
            basis = "live delegation" if guard == "verify" else "Pip’s token"
            record(service, "commit", f"Accepted {basis} and charged ${price}.")
            clock.schedule(clock.now + MINUTE, "receipt")

        elif action == "receipt":
            receipt, _ = ledgers[service][offer_id]
            row["receipt"] = receipt
            record("Pip", "receipt.save", f"Saved {receipt}. Month to date ${spent}.")

    summary = {effect: sum(row["effect"] == effect for row in days)
               for effect in ("booked", "asked", "skipped", "blocked")}
    summary.update(violations=sum(row["violation"] for row in days),
                   conflicts=sum(row["conflict"] for row in days), spent=spent, checks=checks)
    return {"person": person, "cap": cap, "revoke": revoke, "guard": guard,
            "mode": mode, "signal": signal, "days": days, "summary": summary}
