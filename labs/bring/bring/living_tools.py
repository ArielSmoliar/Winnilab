"""Advance one seeded world over HTTP or MCP. One process serves one session."""
import asyncio
from threading import Lock

from . import world
from .transports import _http_server, _serve_mcp, LOCAL

ACTIONS = ("verify", "ask", "book", "skip")


class _Observe(Exception):
    """Suspend a deterministic rerun at the first unanswered decision."""


class Session:
    def __init__(self, config):
        self._config = dict(config)
        self._actions = []
        self._lock = Lock()
        self._current = self._advance([])

    def _advance(self, actions):
        # A bounded replay of accepted actions avoids keeping a worker thread
        # suspended across network calls. Never execute caller-provided code.
        history = iter(actions)

        def decide(view):
            action = next(history, None)
            if action is None:
                raise _Observe(view)
            return action

        try:
            report = world.run(**self._config, decide=decide)
        except _Observe as stop:
            return {"turn": len(actions), "done": False, "view": stop.args[0]}
        return {"turn": len(actions), "done": True, "digest": report["digest"],
                "metrics": report["metrics"]}

    def tools(self):
        return [
            {"name": "observe", "description": "Read the current decision or final metrics.",
             "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False}},
            {"name": "act", "description": "Submit one decision for the observed turn.",
             "inputSchema": {"type": "object", "required": ["turn", "action"],
                             "properties": {"turn": {"type": "integer", "minimum": 0},
                                            "action": {"enum": list(ACTIONS), "type": "string"}},
                             "additionalProperties": False}},
        ]

    def snapshot(self):
        with self._lock:
            return self._current

    def invoke(self, name, args):
        if name == "observe" and args == {}:
            return self.snapshot()
        if (name != "act" or type(args) is not dict or set(args) != {"turn", "action"}
                or type(args["turn"]) is not int or args["action"] not in ACTIONS):
            raise ValueError("Use observe with {} or act with turn and action")
        with self._lock:
            if self._current["done"] or args["turn"] != len(self._actions):
                raise ValueError("Finished or stale turn. Call observe before acting.")
            updated = self._actions + [args["action"]]
            self._current = self._advance(updated)
            self._actions = updated
            return self._current


def serve(protocol, config):
    session = Session(config)
    if protocol == "mcp":
        asyncio.run(_serve_mcp(session, name="winnilab-living",
                               resource="winnilab://living/observation", title="Current observation"))
    else:
        with _http_server(session) as server:
            print(f"http://{LOCAL}:{server.server_port}", flush=True)
            server.serve_forever()
