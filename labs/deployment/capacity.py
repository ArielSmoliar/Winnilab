"""Non-preemptive skill queues in integer minutes. No ticket-specific logic."""
from dataclasses import dataclass
from math import ceil


@dataclass(frozen=True)
class Job:
    key: str
    skill: str
    arrival: int
    minutes: int
    patience: int
    priority: int = 0


def percentile(values, p):
    return sorted(values)[max(0, ceil(len(values)*p/100)-1)] if values else None


def schedule(jobs, capacities, shifts, horizon, outages=()):
    """Serve the highest priority ready job that fits before the shift boundary."""
    if len({j.key for j in jobs}) != len(jobs):
        raise ValueError("duplicate job")
    if any(j.minutes <= 0 or j.patience < 0 or j.arrival < 0 or
           j.skill not in capacities for j in jobs):
        raise ValueError("invalid job")
    if (any(type(n) is not int or n < 0 for n in capacities.values()) or horizon <= 0
            or any(a < 0 or b <= a for a, b in (*shifts, *outages))):
        raise ValueError("invalid schedule")
    windows = []
    for start, end in sorted(shifts):
        if windows and start < windows[-1][1]:
            raise ValueError("overlapping shifts")
        windows.append((start, min(end, horizon)))
    for left, right in outages:
        windows = [piece for a, b in windows
                   for piece in ((a, min(b, left)), (max(right, a), b)) if piece[0] < piece[1]]
    result, metrics = {}, {}
    for skill, capacity in capacities.items():
        waiting = {j.key: (i, j) for i, j in enumerate(jobs) if j.skill == skill}
        busy = 0
        for start, end in windows:
            free = [start] * capacity
            while free and waiting and min(free) < end:
                worker = free.index(min(free))
                now = free[worker]
                choices = [(j.priority, j.arrival, i, j) for i, j in waiting.values()
                           if j.arrival <= now <= j.arrival + j.patience and now + j.minutes <= end]
                if not choices:
                    free[worker] = min((j.arrival for _, j in waiting.values()
                                        if j.arrival > now), default=end)
                    continue
                job = min(choices)[-1]
                free[worker] += job.minutes
                result[job.key] = dict(status="done", worker=f"{skill}-{worker}",
                                       start=now, end=free[worker], wait=now-job.arrival)
                busy += job.minutes
                del waiting[job.key]
        for _, j in waiting.values():
            until = j.arrival + j.patience
            result[j.key] = dict(status="abandoned" if until < horizon else "pending",
                                 start=None, end=None, worker=None,
                                 wait=max(0, min(horizon, until)-j.arrival))
        staffed = capacity * sum(max(0, b-a) for a, b in windows)
        pool = [j for j in jobs if j.skill == skill]
        pending = sum(result[j.key]["status"] == "pending" for j in pool)
        depth = max((sum(j.arrival <= t < j.arrival + result[j.key]["wait"] for j in pool)
                     for t in {j.arrival for j in pool}), default=0)
        metrics[skill] = dict(staffed_hours=staffed/60, busy_minutes=busy,
                              utilization=busy/staffed if staffed else None,
                              peak_waiting=depth, backlog=pending)
    return result, metrics
