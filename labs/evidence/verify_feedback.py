"""Check the optional LangSmith SDK with a synthetic run and no network."""
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import UUID

from evidence_lab.feedback import export
from evidence_lab.langsmith_feedback import deliver, evaluator
from evidence_lab.incident import read
from evidence_lab.studio_replay import regression
from winnilab.bundle import canonical


def offline(event, args):
    if event.startswith(("socket.", "subprocess.")):
        raise RuntimeError("Evaluator must stay offline")


def main():
    sys.addaudithook(offline)
    from langsmith.evaluation import EvaluationResult
    from langsmith.schemas import Feedback, FeedbackCreate, Run

    examples = Path(__file__).resolve().parent / "examples"
    trace = examples / "providers/langsmith.json"
    ledger = examples / "studio/ledger.json"
    run = Run(id=UUID("10000000-0000-4000-8000-000000000001"), name="fictional",
              start_time=datetime(2026, 1, 1, tzinfo=timezone.utc), run_type="chain",
              inputs={}, outputs={"verdict": "pass"})
    with TemporaryDirectory() as tmp:
        case = Path(tmp)

        fork = case / "fork.json"
        fork.write_bytes(canonical(regression(read(trace), read(ledger), provider="langsmith")))
        for branch, expected in (("baseline", "fail"), ("repair", "pass")):
            options = dict(branch=branch, provider="langsmith")
            folder = case / branch
            export(folder, fork, trace, ledger, **options)
            judge = evaluator(folder, trace, ledger, run_id=run.id, **options)
            records = {}
            for _ in range(2):
                result = judge.evaluate_run(run)
                decoded = EvaluationResult.model_validate_json(result.model_dump_json())
                key = (decoded.target_run_id, decoded.key)
                records.setdefault(key, set()).add(decoded.value)
            if records != {(run.id, "winnilab.studio.v1." + branch): {expected}}:
                raise SystemExit("SDK result did not round trip")
            # Exercise the actual SDK write and read models against an in-memory transport.
            saved = {}

            def transport(method, path, key, payload=None):
                if method == "GET":
                    return saved.get(path)
                model = FeedbackCreate.model_validate(payload)
                record = model.model_dump(mode="json", exclude_none=True)
                record.update(created_at=run.start_time, modified_at=run.start_time)
                response = Feedback.model_validate(record)
                saved["/feedback/" + str(response.id)] = response.model_dump(mode="json")

            with patch("evidence_lab.langsmith_feedback._request", transport):
                config = dict(destination="https://api.smith.langchain.com", api_key="fictional",
                              run_id=run.id, session_id=UUID(int=2))
                outcomes = [deliver(folder, trace, ledger, **config, **options) for _ in range(2)]
            if outcomes != ["created", "unchanged"] or len(saved) != 1:
                raise SystemExit("SDK import was not idempotent")
            print("LangSmith", version("langsmith"), branch, expected, "twice, one consistent result")


if __name__ == "__main__":
    main()
