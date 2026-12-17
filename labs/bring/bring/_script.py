"""Shared checks for local SDK scripts. Trusted Python runs in process."""
import json


class Script:
    def __init__(self, names, calls, invoke):
        if (not names or not all(isinstance(n, str) and n for n in names)
                or len(set(names)) != len(names)):
            raise ValueError("Provide uniquely named tools")
        self.calls = []
        for call in calls:
            if (not isinstance(call, (tuple, list)) or len(call) != 2
                    or not isinstance(call[0], str) or call[0] not in names
                    or not isinstance(call[1], str)):
                raise ValueError("Map each scripted call to a declared tool and a string key")
            self.calls.append(tuple(call))
        if not self.calls:
            raise ValueError("Provide at least one tool call")
        self.invoke = invoke
        self.results = []

    def call(self, name, key):
        n = len(self.results)
        if n >= len(self.calls) or (name, key) != self.calls[n]:
            raise RuntimeError("Unexpected SDK dispatch")
        value = self.invoke(name, key)
        if not isinstance(value, dict):
            raise ValueError("Simulated tools must return JSON objects")
        # Freeze the service reply before the next call can change service state.
        self.results.append(json.loads(json.dumps(value, allow_nan=False)))
        return self.results[-1]

    def verify(self, observed):
        if len(self.results) != len(self.calls) or observed != self.results:
            raise RuntimeError("Incomplete or inconsistent SDK results")
        return observed
