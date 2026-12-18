"""Replayable comparisons shared by the local IDE, CLI and regression checks."""
from copy import deepcopy
from importlib.resources import files

from winnilab import bundle
from winnilab.cli import _difference

from . import forking
from .fork_cli import compare
from .inventory import _require_keys

FORMAT = "winnilab-ide/1"


def presets():
    """Return fresh, editable copies of the two shipped Fork Lab cases."""
    folder = files("bring").joinpath("ide")
    return {name: bundle.decode(folder.joinpath(filename).read_bytes())
            for name, filename in (("Camera rental", "camera.json"),
                                   ("Library loans", "library.json"))}


def _encode(artifact):
    raw = bundle.canonical(artifact)
    if len(raw) > bundle.MAX_BYTES:
        raise ValueError("The complete workspace must fit in 16 MiB")
    return raw


def run(config, *, policies=None):
    """Run a Fork Lab case with the caller's explicitly registered policies."""
    return forking.run(config, policies=policies)


def fork(parent, checkpoint, policy, *, policies=None):
    """Verify the parent, resume its pending decision and check against a fresh run."""
    branch = forking.fork(parent, checkpoint, policy, policies=policies)
    comparison = compare(parent, branch, policies=policies)
    artifact = dict(format=FORMAT, parent=deepcopy(parent), checkpoint=checkpoint,
                    policy=policy, branch=branch, comparison=comparison)
    _encode(artifact)
    return artifact


def verify(artifact, *, policies=None):
    """Rebuild every field. A verified branch still has its own business verdict."""
    _require_keys(artifact, ("format", "parent", "checkpoint", "policy",
                             "branch", "comparison"), "Workspace")
    if artifact["format"] != FORMAT:
        raise ValueError(f"Expected a {FORMAT} workspace")
    raw = _encode(artifact)
    fresh = fork(artifact["parent"], artifact["checkpoint"], artifact["policy"],
                 policies=policies)
    if raw != _encode(fresh):
        path = _difference(fresh, artifact, "workspace")
        raise ValueError(f"Replay mismatch at {path}")
    return fresh
