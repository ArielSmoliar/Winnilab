"""Edit the two factories, then run this file from the extracted benchmark ZIP."""
from labs.benchmark.comparisons import agents
from winnilab.benchmark import compare_agents


def original():
    return agents.baseline()


def update():
    # Change this to agents.mixed() to see CI catch a regression.
    # Or return your own function accepting a view and returning an action.
    return agents.focused()


if __name__ == "__main__":
    report = compare_agents(original, update, baseline_version="original-1", candidate_version="update-1")
    report.export("comparison.json")
    report.export("comparison.xml")
    print(report.summary())
    raise SystemExit(report.exit_code)
