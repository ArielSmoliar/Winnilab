"""Compare fictional support costs under ordinary and peak arrivals."""
import argparse
import json
from pathlib import Path

from .. import calibration, pilot
from . import build


def money(micros):
    if micros is None:
        return "unknown"
    sign = "-" if micros < 0 else ""
    return f"{sign}${abs(micros) / 1_000_000:,.2f}"


def render(report):
    prices = report["prices"]
    lines = ["# Fictional support costs over 19 days", "",
             f"Estimated USD · {prices['revision']} · rates dated {prices['as_of']}",
             "Five intake days and fourteen more days of paid coverage. "
             "The lowest-hour rosters below meet initial queue limits only.",
             "No staffing change or deployment is authorized.",
             "Calibration gaps · " + ", ".join(report["calibration_gaps"] or ["none declared"])]
    for load, sweep in report["loads"].items():
        lines.extend(["", f"## {load.title()} demand", "",
                      "| Mode | General | Specialists | UTC end | Paid hours | Mean handle min | "
                      "Durable | Late replies | Lost follow-ups | Total | Per case | Per durable |",
                      "| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"])
        for mode, row in sweep["least_hours_for_queue"].items():
            cost = row["cost_usd_micros"]
            cells = (mode, row["general"], row["specialist"], row["closes"], row["paid_hours"],
                     row["average_handle_minutes"], f"{row['durable']}/{row['assigned']}",
                     row["late_replies"], row["unserved_followups"], money(cost["total"]),
                     money(cost["per_assigned"]), money(cost["per_durable"]))
            lines.append("| " + " | ".join(map(str, cells)) + " |")
        feasible = [m for m, ok in sweep["any_within_limits"].items() if ok]
        lines.extend(["", "Modes with a feasible roster · " + ", ".join(feasible or ["none"])])
        for mode, row in sweep["least_hours_for_queue"].items():
            for segment, misses in row["breaches"].items():
                lines.append(f"- {mode} · {segment} · " + ", ".join(misses or ["pending follow-up"]))
        check = sweep["sensitivity"]
        if not check:
            lines.append("Insufficient coverage for a paired comparison.")
            continue
        lines.extend(["", "Cost per durable resolution relative to people alone. "
                      "Ranges span the tested assumptions, including failed coverage."])
        for mode, bounds in check["scenario_ranges"].items():
            parity = check["variants"]["base"]["versus_human"][mode]["break_even"]
            ceiling = "unknown" if parity is None else (
                money(parity["max_usd_micros_per_call"]) if parity["possible"] else "no nonnegative price")
            values = bounds["unit_cost_difference_usd_micros"]
            span = " to ".join(map(money, values)) if values else "unknown"
            lost = ", ".join(bounds["lost_queue_coverage"] or ["none"])
            lines.append(f"- {mode} · paired difference {span} · base model call ceiling {ceiling} "
                         f"· lost queue coverage under {lost}")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices", type=Path, help="dated fictional USD price file")
    parser.add_argument("--calibration", type=Path, help="aggregate M27 calibration report")
    parser.add_argument("--json", action="store_true", help="include every tested candidate and bill")
    args = parser.parse_args()
    try:
        prices = pilot.read(args.prices) if args.prices else None
        baseline = calibration.read(args.calibration) if args.calibration else None
        if (args.prices and prices is None) or (args.calibration and baseline is None):
            raise ValueError("file contained null")
        report = build(prices, baseline)
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        parser.error("check price and calibration files")
    print(json.dumps(report, sort_keys=True, allow_nan=False) if args.json else render(report))


if __name__ == "__main__":
    main()
