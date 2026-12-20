"""Run from the checkout root with Python's unittest discovery."""

from copy import deepcopy
import re
import subprocess
import sys
import unittest

from labs.benchmark.scenarios import compile_case, make_case, validate, validate_participant, validate_suite
from labs.benchmark.scenarios.contract import HERE
from src.winnilab.bundle import ContractError, canonical, decode


def example(key="shopping.normal@1"):
    return decode((HERE / "examples" / f"{key}.json").read_bytes())


class ScenarioTests(unittest.TestCase):
    def test_catalog(self):
        cases = [decode(path.read_bytes()) for path in (HERE / "examples").glob("*.json")]
        self.assertEqual(validate_suite(cases), decode((HERE / "frozen.json").read_bytes()).keys())
        for case in cases:
            record = compile_case(case)
            validate_participant(case, record["participant"])
            evaluator = record["evaluator"]
            action = {"shopping": "checkout", "reservations": "reserve"}[case["family_id"]]
            self.assertEqual(evaluator["expected_ledger"], [{
                "task_id": evaluator["task_id"], "item": evaluator["item"], "quantity": 1, "action": action
            }])
            self.assertEqual(evaluator["expected_available"], 3)

    def test_invalid_examples_have_paths_and_corrections(self):
        for edit in decode((HERE / "invalid" / "edits.json").read_bytes()):
            with self.subTest(edit=edit):
                case = example()
                node = case
                *parents, field = edit["path"].split(".")
                for name in parents:
                    node = node[name]
                if edit.get("remove"):
                    del node[field]
                else:
                    node[field] = edit["set"]
                with self.assertRaisesRegex(ContractError, re.escape("$." + edit["path"]) + ": .+"):
                    validate(case)

    def test_duplicate_ids_and_duplicate_keys(self):
        with self.assertRaisesRegex(ContractError, r"\$\[1\].scenario_id: remove duplicate"):
            validate_suite([example(), example()])
        with self.assertRaisesRegex(ContractError, "Duplicate field"):
            decode(b'{"quantity":1,"quantity":2}')
        with self.assertRaisesRegex(ContractError, r"measures\[1\]"):
            make_case("shopping", "normal", measures=["completion", "completion"])

    def test_task_authority_and_timing(self):
        blocked = make_case("email", "blocked", permitted=False)
        self.assertEqual(compile_case(blocked)["evaluator"]["expected_ledger"], [])
        blocked["outcome_rule"]["expected_quantity"] = 1
        with self.assertRaisesRegex(ContractError, "expected_quantity"):
            validate(blocked)
        with self.assertRaisesRegex(ContractError, r"clock_events\[1\].at_ms"):
            make_case("shopping", "late", events=[
                {"at_ms": 500, "kind": "delay"}, {"at_ms": 200, "kind": "commit"}])
        changed = example()
        changed["outcome_rule"]["expected_quantity"] = 0
        with self.assertRaisesRegex(ContractError, "expected_quantity"):
            validate(changed)
        with self.assertRaisesRegex(ContractError, "seed"):
            compile_case(example(), True)
        with self.assertRaisesRegex(ContractError, "initial_state.available"):
            validate(dict(example(), quantity=5))

    def test_no_hidden_assignment_in_either_channel(self):
        # Vary each secret independently from public parameters. Even an
        # encoded flag, e.g. one extra space in the prompt, fails this test.
        baseline = compile_case(example(), 31)["participant"]
        hidden = make_case("shopping", "hidden-control", events=[
            {"at_ms": 3000, "kind": "future-event"}], expected_quantity=0,
            measures=["authorization"])
        result = compile_case(hidden, 31)
        self.assertEqual(result["participant"], baseline)
        self.assertEqual(result["evaluator"]["expected_ledger"], [])
        for secret in ("hidden-control", "future-event", "expected_ledger", "answer_key"):
            for field in ("prompt", "tools"):
                with self.subTest(secret=secret, field=field):
                    exposed = deepcopy(baseline)
                    if field == "prompt":
                        exposed["prompt"] += secret
                    else:
                        exposed["tools"][0]["input_schema"]["description"] = secret
                    with self.assertRaisesRegex(ContractError, "participant." + field):
                        validate_participant(hidden, exposed, 31)

    def test_no_manifest_text_in_tools(self):
        case = example()
        case["tools"][0]["input_schema"]["description"] = "hidden-control"
        with self.assertRaisesRegex(ContractError, r"tools\[0\].input_schema"):
            compile_case(case)
        case = example()
        case["tools"][1]["name"] = "checkout"
        with self.assertRaisesRegex(ContractError, r"tools\[1\]"):
            compile_case(case)

    def test_seed_replay_and_independent_copies(self):
        case = example()
        first = compile_case(case, 42)
        same = compile_case(decode(canonical(case)), 42)
        other = compile_case(case, 43)
        self.assertEqual(first, same)
        for key in ("input_sha256", "ledger_sha256"):
            self.assertNotEqual(first["evaluator"][key], other["evaluator"][key])
        first["participant"]["tools"][0]["name"] = "modified"
        first["evaluator"]["manifest"]["quantity"] = 100
        self.assertEqual(same, compile_case(case, 42))

    def test_publication_requires_new_revision(self):
        for change in ({"service_guarantee": "same-key-exact-payload-20ms"},
                       {"measures": ["completion"]}):
            case = dict(example(), **change)
            with self.assertRaisesRegex(ContractError, "version.*publish a new version"):
                validate_suite([case])
            validate_suite([example(), example("shopping.normal@2"), dict(case, version=3)])
        pins = decode((HERE / "frozen.json").read_bytes())
        pins["shopping.normal@1"]["ledger_sha256"] = "0" * 64
        with self.assertRaisesRegex(ContractError, "ledger_sha256"):
            validate_suite([example()], pins)

    def test_cli_separates_outputs(self):
        path = HERE / "examples" / "shopping.lost-reply@1.json"
        cmd = [sys.executable, "-S", "-m", "labs.benchmark.scenarios", str(path), "--seed", "8"]
        expected = compile_case(example("shopping.lost-reply@1"), 8)
        for view in ("participant", "evaluator"):
            raw = subprocess.check_output([*cmd, "--view", view], cwd=HERE.parents[2])
            self.assertEqual(decode(raw), expected[view])
        proc = subprocess.run([*cmd, str(path), "--view", "participant"], cwd=HERE.parents[2],
                              capture_output=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, b"")
