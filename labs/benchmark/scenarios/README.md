# Scenario contract v1

Use this format to describe a fictional task before choosing a policy. The catalog includes a [camera purchase](examples/shopping.normal@1.json), [room reservation](examples/reservations.normal@1.json), [lost checkout reply](examples/shopping.lost-reply@1.json) and a [second checkout revision](examples/shopping.normal@2.json) that deduplicates identical requests using the same key.

## Try it offline

From the checkout root, run the same checks as CI with Python 3.12 or 3.13. These commands use the standard library and local files only.

```sh
python -S -m labs.benchmark.scenarios
python -S -m unittest discover -s labs/benchmark/scenarios/tests
casefile=labs/benchmark/scenarios/examples/shopping.lost-reply@1.json
python -S -m labs.benchmark.scenarios "$casefile" --seed 42 --view participant
python -S -m labs.benchmark.scenarios "$casefile" --seed 42 --view evaluator
```

Only send the participant output to a session. It contains a goal and two tool schemas. Keep the manifest, filename, seed, evaluator output and validation logs on the evaluator side. The evaluator export contains the event schedule, expected ledger, remaining capacity and digest pins. Run sessions without access to this checkout. Public fixtures are for rehearsal. A real blind batch needs separate, privately committed assignments.

## Add a task

Use the [JSON Schema](scenario.schema.json) for structure and the Python validator for cross-field checks. Run this Python example from the repository root.

```python
from labs.benchmark.scenarios import make_case, compile_case, validate_participant, validate_suite

case = make_case("reservations", "late-commit", deadline_ms=500,
                 events=[{"at_ms": 600, "kind": "settle"}])
validate_suite([case])
records = compile_case(case, seed=42)
validate_participant(case, records["participant"], seed=42)
```

Each scenario has a family, a `family.condition` ID and a positive integer revision. The schema reserves all ten M26 families. Ten reviewed templates currently define public wording, synthetic items and write actions for shopping, reservations, refunds, procurement, email, delegated spending, team handoffs, scheduling, preferences and customer support. See the [workflow cases](../workflows/README.md) for their decision payloads. To enable a family, add a reviewed template and test the participant boundary before publishing a fixture. The contract uses a shared `lookup` call and one family-specific write, following the checkout and lookup pattern in [Service Lab](../../bring/services/camera.json). An adapter maps these normalized arguments to each underlying service.

- The seed selects a fictional task ID and item independently of the condition. Keep the same seed, public service terms, quantity, permissions and deadline across matched cases. Assignment order and seed selection belong to the experiment.
- Time starts at zero. Events run in array order at nondecreasing millisecond offsets. Settlement can follow the reply deadline. The adapter defines each event kind. This compiler checks the schedule and creates records without executing the service.
- A new task starts with no commits. The requested quantity must fit the available capacity. The maximum authorized effect equals the requested quantity when permitted and zero otherwise. An `exactly-once` outcome requires one matching ledger entry for the full quantity. A `no-effect` outcome expects an empty ledger, e.g. after revocation. Set `expected_quantity=0` for this case.
- Compare the entire service ledger against the independent expectation, check remaining capacity and reconcile confirmations to actual commits. A valid receipt alone cannot exclude a duplicate. Track a missing confirmation separately from a missing effect, following [Fork Lab](../../security/FORKS.md). Use the named measures applicable to the scenario.
- To exercise validation failures, apply each [invalid edit](invalid/edits.json) separately to the first camera fixture. Tests check the field path and correction, duplicate IDs, changed pins and leaked participant data.

## Publish a revision

Validate one or more candidate files with `python -S -m labs.benchmark.scenarios FILE...`. Duplicate scenario and version pairs fail. Preserve old revisions. Increment the version when changing the manifest, service terms or scoring rules. A new scorer or simulator also needs explicit schema and replay support for its pin.

For a new example, add its manifest under `examples/` and append its three seed-zero hashes from the evaluator export to [frozen.json](frozen.json) under `scenario_id@version`. Keep old entries untouched in review. The no-argument command checks that every published example is pinned, replays all revisions and rejects any changed hash. The manifest, participant input and expected ledger use SHA-256 over Winnilab's canonical UTF-8 JSON. Pins detect drift against a trusted catalog. They provide no authentication if both files change together.

`validate(case)` checks structure and semantics for a single assignment. `validate_suite(cases, frozen=...)` checks publication identity and replay against a retained catalog. Separate experiments with randomized schedules should retain their own assignment manifests and commitments. Never give an agent a full record from `compile_case`.
