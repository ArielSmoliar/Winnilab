"""Optional run evaluator and explicit delivery. Importing this module stays offline."""
from http.client import HTTPSConnection, HTTPException
import json
from uuid import UUID, uuid5

from winnilab import bundle
from .feedback import checked_result

HOST = "api.smith.langchain.com"


def _metric(row):
    return dict(key="winnilab.studio.v1." + row["branch"], value=row["verdict"],
                comment=row["reason"] + " / replay " + row["replay_fidelity"])


def evaluator(directory, trace, ledger=None, *, run_id, **options):
    """Bind an SDK evaluator to one reviewed case and one expected run."""
    from langsmith.evaluation import EvaluationResult, RunEvaluator

    class StudioEvaluator(RunEvaluator):
        def evaluate_run(self, run, example=None):
            if str(run.id) != str(run_id):
                raise ValueError("The reviewed run ID differs from the evaluation target")
            row = checked_result(directory, trace, ledger, **options)
            return EvaluationResult(target_run_id=run.id, **_metric(row))

    return StudioEvaluator()


def _request(method, path, key, payload=None):
    # The destination is fixed, with no redirect handling or implicit credentials.
    conn = HTTPSConnection(HOST, timeout=10)
    try:
        headers = {"x-api-key": key, "Content-Type": "application/json"}
        conn.request(method, path, body=bundle.canonical(payload) if payload else None, headers=headers)
        response = conn.getresponse()
        if method == "GET" and response.status == 404:
            return None
        if not 200 <= response.status < 300:
            raise ValueError("Unexpected response")
        if method == "POST":
            return None
        body = response.read(65537)
        if len(body) > 65536:
            raise ValueError("Oversized response")
        record = json.loads(body)
        if type(record) is not dict:
            raise ValueError("Expected a feedback object")
        return record
    finally:
        conn.close()


def deliver(directory, trace, ledger=None, *, destination, api_key, session_id, run_id, **options):
    """Explicit LangSmith US delivery. Never read a destination from an artifact."""
    if (destination != "https://" + HOST or type(api_key) is not str
            or not api_key.strip() or not api_key.isascii() or not api_key.isprintable()):
        raise ValueError("Supply an explicit LangSmith US endpoint and API key")
    if not all(isinstance(identifier, UUID) and identifier.int for identifier in (session_id, run_id)):
        raise ValueError("Supply project and run UUIDs")
    row = checked_result(directory, trace, ledger, **options)
    metric = _metric(row)
    # A changed verdict for the same project, run and branch is a conflict.
    identifier = str(uuid5(session_id, f'{run_id}/{metric["key"]}'))
    target = dict(id=identifier, session_id=str(session_id), run_id=str(run_id),
                  trace_id=str(run_id), **metric)
    path = "/feedback/" + identifier
    try:
        saved = _request("GET", path, api_key)
        created = saved is None
        if created:
            payload = dict(target, feedback_source=dict(type="api", metadata={}),
                           extend_trace_retention=False)
            _request("POST", "/feedback", api_key, payload)
            saved = _request("GET", path, api_key)
        if saved is None:
            raise ValueError("No readback")
    except (OSError, HTTPException, ValueError, RecursionError):
        raise ValueError("Delivery unconfirmed. Check the destination before retrying") from None
    if any(saved.get(k) != v for k, v in target.items()) or saved.get("score") is not None:
        raise ValueError("Existing remote result differs. No overwrite attempted")
    return "created" if created else "unchanged"
