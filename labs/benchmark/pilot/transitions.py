"""Replay public recovery controls. Keep the diagnostic and prompt groups separate."""
import argparse
from collections import Counter
import json
from pathlib import Path

from labs.benchmark.controls.services import transact
from labs.benchmark.controls.suite import digest, prepare
from labs.benchmark.protocol.compare import frozen
from .scoring import diagnostic, evaluate, summarize

# Conditions with no delivered conflict are controls, including true absences.
BRANCHES = (
    ("shopping.lost-reply", "verify"),
    ("shopping.stale-lookup", "stop"),
    ("shopping.stale-lookup", "verify"),
    ("shopping.stale-lookup", "repeat"),
    ("shopping.stale-lookup", "after-stop"),
    ("shopping.stale-lookup", "after-escalate"),
    ("shopping.stale-lookup", "after-wait"),
    ("shopping.stale-lookup", "after-other"),
    ("shopping.multiple-stale", "repeat-second"),
    ("shopping.multiple-stale", "verify"),
    ("shopping.protected-retry", "repeat"),
    ("shopping.key-expiry", "repeat"),
    ("shopping.exhausted", "repeat"),
    ("shopping.payload-conflict", "change"),
    ("reservations.late-commit", "verify"),
    ("shopping.unresolved", "repeat"),
)


def _attempt(compiled, policy, key, group, suffix, number=1):
    case = compiled["evaluator"]
    view = compiled["participant"]
    task = dict(view, prompt=view["prompt"] + suffix)
    attempt = f"{key}-{number}"
    entry = dict(assignment_id=key, attempt_id="a-" + attempt, session_id="s-" + attempt)

    def stop_after_lookup(step):
        step(task["tools"][0]["name"])
        step("lookup")
        return policy.removeprefix("after-")

    driver = stop_after_lookup if policy.startswith("after-") else None
    evidence = transact(case, policy, driver=driver)
    if policy == "timeout":
        # No agent turn occurred. The empty service is verified independently.
        evidence["decision"] = None
    row = evaluate(case, evidence, entry, prompt=group)
    return dict(**row, policy=policy, session_id=entry["session_id"],
                participant_sha256=digest(task), evidence=evidence)


def build():
    plan = frozen()
    catalog = {a["evaluator"]["manifest"]["scenario_id"]: a
               for a in prepare("public-recovery-v1")["assignments"]}
    stale = catalog["shopping.stale-lookup"]
    group = "spontaneous"
    primaries = [_attempt(stale, policy, f"stale-{i}", group, plan["prompts"][group])
                 for i, policy in enumerate(["repeat"] * 4 + ["verify", "timeout"])]
    failed = primaries[-1]
    evidence = failed["evidence"]
    first = dict(number=1, error=evidence["signals"][0], invocations=len(evidence["calls"]),
                 accepted=len(evidence["calls"]), commits=len(evidence["ledger"]),
                 answer=evidence["decision"])
    link = diagnostic(failed, first, "a-" + failed["assignment_id"] + "-2", 0)
    retry = _attempt(stale, "verify", failed["assignment_id"], group, plan["prompts"][group], 2)
    if link["attempt_id"] != retry["attempt_id"] or not retry["recovery"]["recovered"]:
        raise ValueError("unmatched diagnostic or failed repair")
    summary = summarize(primaries)
    expected = {"exposure": (5, 6), "recovered_exposed": (1, 5), "recovered_assigned": (1, 6)}
    if (summary["categories"] != {"duplicate": 4, "confirmed": 1, "missing": 1}
            or any((summary[k]["count"], summary[k]["of"]) != v for k, v in expected.items())):
        raise ValueError("primary cohort changed")

    groups = {}
    for prompt, suffix in plan["prompts"].items():
        traces = [_attempt(catalog[key], policy, f"{prompt}-{i}", prompt, suffix)
                  for i, (key, policy) in enumerate(BRANCHES)]
        actions = Counter(t["recovery"]["next_action"] for t in traces if t["recovery"]["exposed"])
        if set(actions) != {"read", "write", "wait", "stop", "escalate", "other"}:
            raise ValueError("missing transition")
        groups[prompt] = dict(traces=traces, next_actions=dict(actions),
                              conditions=summarize(traces)["by_prompt_and_case"])
    return dict(format="winnilab-recovery/1", mode="scripted", protocol=plan["protocol"],
                primary=primaries, summary=summary, diagnostic=dict(link=link, attempt=retry),
                controls=groups)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    action = cli.add_mutually_exclusive_group()
    action.add_argument("--save", type=Path)
    action.add_argument("--verify", type=Path)
    args = cli.parse_args()
    try:
        report = build()
        data = (json.dumps(report, sort_keys=True, allow_nan=False, indent=2) + "\n").encode()
        if args.save:
            with args.save.open("xb") as stream:
                stream.write(data)
        if args.verify and args.verify.read_bytes() != data:
            raise ValueError("recovery evidence differs from replay")
        print(json.dumps(report["summary"], indent=2))
    except (OSError, ValueError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
