"""Run an inventory policy in a local visual workspace or replay a saved comparison."""
import argparse
from http.server import ThreadingHTTPServer
from importlib import import_module
from importlib.resources import files
import re
import secrets
import sys
from pathlib import Path
from threading import Lock

from winnilab import bundle, viewer
from winnilab.cli import _publish
from . import forking, workspace
from .inventory import _require_keys


def catalog(policies=None, case=None):
    presets = workspace.presets()
    if case is not None:
        workspace.run(case, policies=policies)
        presets["Custom"] = case
    return dict(presets=presets, policies=[*forking.POLICIES, *(policies or {})])


def page(saved=None):
    folder = files("bring").joinpath("ide")
    def asset(name):
        return folder.joinpath(name).read_text(encoding="utf-8")
    html = viewer.embed_logo(asset("index.html"))
    data = bundle.canonical(saved).decode().replace("<", r"\u003c")
    scripts = "(async()=>{\n" + asset("runtime.js").replace("@SAVED@", data) + "\n" + asset("app.js")
    scripts += "\n})().catch(e=>{document.body.textContent=e.message})"
    return (html.replace("@STYLE@", asset("style.css"))
            .replace("@RUNTIME@</script>\n<script>@JS@", scripts)).encode()


class Server(ThreadingHTTPServer):
    """Session-local runner. Only the CLI can register a Python callback."""
    def __init__(self, policies=None, case=None, port=0):
        self.policies = policies
        self.catalog = catalog(policies, case)
        self.page = page()
        self.lock = Lock()
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.token = secrets.token_urlsafe(32)
        self.url = f"http://{self.host}/#{self.token}"

    def dispatch(self, action, body):
        if action == "catalog":
            _require_keys(body, (), "Catalog")
            return self.catalog
        if action == "run":
            return workspace.run(body, policies=self.policies)
        if action == "fork":
            _require_keys(body, ("parent", "checkpoint", "policy"), "Fork")
            return workspace.fork(**body, policies=self.policies)
        return workspace.verify(body, policies=self.policies)


class Handler(viewer.Handler):
    def do_GET(self):
        if not self.allowed(asset=True):
            return self.reply(403)
        if self.path != "/":
            return self.reply(404)
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(self.server.page)))
        self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; "
                         "style-src 'unsafe-inline'; img-src data:; connect-src 'self'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(self.server.page)

    def do_POST(self):
        if not self.allowed(write=True):
            return self.reply(403)
        if self.path not in ("/catalog", "/run", "/fork", "/verify"):
            return self.reply(404)
        if self.headers.get_content_type() != "application/json":
            return self.reply(415)
        sizes = self.headers.get_all("Content-Length", [])
        if (self.headers.get_all("Transfer-Encoding") or len(sizes) != 1
                or not re.fullmatch("[0-9]{1,8}", sizes[0]) or int(sizes[0]) > bundle.MAX_BYTES):
            return self.reply(400)
        try:
            self.connection.settimeout(5)
            raw = self.rfile.read(int(sizes[0]))
            if len(raw) != int(sizes[0]):
                return self.reply(400)
            request = bundle.decode(raw)
            with self.server.lock:
                result = self.server.dispatch(self.path[1:], request)
            self.data(result)
        except TimeoutError:
            self.reply(408)
        except (ValueError, RecursionError) as exc:
            self.data({"error": str(exc)}, 400)
        except Exception:
            self.data({"error": "The local policy failed. Check its input and return value."}, 400)


def _policies(spec):
    if spec is None:
        return None
    module, sep, name = spec.partition(":")
    if not sep or not name.isidentifier() or not all(k.isidentifier() for k in module.split(".")):
        raise ValueError("Use an importable module:function as the agent")
    callback = getattr(import_module(module), name, None)
    if not callable(callback):
        raise ValueError("The named policy must be callable")
    return {"connected": callback}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="winnilab-ide", description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action, desc in (("serve", "open a loopback workspace"), ("run", "save a parent and fork"),
                         ("verify", "recompute both versions"), ("check", "require a passing branch")):
        command = sub.add_parser(action, help=desc)
        command.add_argument("--agent", help="trusted installed module:function, registered as connected")
        if action == "serve":
            command.add_argument("--case", type=Path, help="add a custom M14 case")
        elif action == "run":
            command.add_argument("case", type=Path)
            command.add_argument("--at", required=True)
            command.add_argument("--policy", required=True)
            command.add_argument("-o", "--output", required=True, type=Path)
        else:
            command.add_argument("file", type=Path)
    args = parser.parse_args(argv)
    try:
        policies = _policies(args.agent)
        if args.action == "serve":
            with Server(policies, bundle._read(args.case) if args.case else None) as server:
                print(server.url, flush=True)
                try:
                    server.serve_forever()
                except KeyboardInterrupt:
                    pass
            return 0
        if args.action == "run":
            parent = workspace.run(bundle._read(args.case), policies=policies)
            trial = workspace.fork(parent, args.at, args.policy, policies=policies)
            _publish(args.output, bundle.canonical(trial))
        else:
            trial = workspace.verify(bundle._read(args.file), policies=policies)
        branch = trial["branch"]
        print(bundle.canonical(dict(parent=trial["parent"]["verdict"], branch=branch["verdict"],
                                    checkpoint=trial["checkpoint"], digest=branch["digest"],
                                    mismatches=branch["mismatches"])).decode())
        if args.action == "check":
            return {"pass": 0, "fail": 1, "inconclusive": 3, "stopped": 4}[branch["verdict"]]
        return 0
    except (ValueError, OSError, ImportError, RecursionError) as exc:
        print(f"Workspace stopped. {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
