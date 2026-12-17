"""Offline experiment for a single sailing. Uses the installed Winnilab scheduler."""
from itertools import product

from winnilab.engine import Scheduler


class Sailing:
    def __init__(self, seats):
        self.available = list(seats)
        self.tickets = {}

    def reserve(self, key):
        # A retry can retrieve its seat even when the sailing is full.
        if key in self.tickets:
            return "reused", self.tickets[key]
        if not self.available:
            return "sold out", None
        seat = self.available.pop(0)
        self.tickets[key] = seat
        return "assigned", seat


def simulate(policy, fault, seats):
    clock = Scheduler()
    sailing = Sailing(seats)
    job_key = "passenger-17" if policy == "shared" else None
    receipt = None
    replies = []
    clock.schedule(0, ("dispatch", "primary"))
    for _, (action, value) in clock:
        if action == "dispatch":
            if value == "primary" and fault == "before":
                clock.schedule(clock.now, ("crash", None))
                continue
            result, seat = sailing.reserve(job_key or value)
            replies.append(result)
            if seat is None:
                continue
            callback = clock.schedule(clock.now + 10, ("save", seat))
            if value == "primary" and fault == "after":
                clock.schedule(clock.now + 1, ("crash", callback))
        elif action == "crash":
            if value is not None:
                clock.cancel(value)
            clock.schedule(clock.now + 2000, ("dispatch", "backup"))
        elif action == "save":
            receipt = value
    return list(sailing.tickets.values()), receipt, replies


def main():
    print("Seats  Policy  Crash   Replies                 Held     Receipt  Check")
    for capacity, policy, fault in product((1, 2), ("local", "shared"), ("none", "before", "after")):
        inventory = ("2A", "2B")[:capacity]
        held, receipt, replies = simulate(policy, fault, inventory)
        ok = held == [receipt]
        if fault == "after" and policy == "local":
            assert held == list(inventory) and not ok
            assert receipt == ("2B" if capacity == 2 else None)
            assert replies == ["assigned", "assigned" if capacity == 2 else "sold out"]
        else:
            assert ok and receipt == "2A"
            assert replies == (["assigned", "reused"] if fault == "after" else ["assigned"])
        print(f"{capacity:5}  {policy:6}  {fault:6}  {', '.join(replies):22}  "
              f"{','.join(held):7}  {receipt or '-':7}  {'pass' if ok else 'fail'}")


if __name__ == "__main__":
    main()
