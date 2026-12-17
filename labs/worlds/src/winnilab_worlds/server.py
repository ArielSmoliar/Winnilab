"""Serve only the built-in worlds and bounded, typed inputs on loopback."""
from winnilab_lab.server import Lab
from .experiment import validate, month


class Worlds(Lab):
    package = __package__
    resources = {"/": ("index.html", "text/html"),
                 "/worlds.js": ("worlds.js", "text/javascript"),
                 "/worlds.css": ("worlds.css", "text/css")}
    endpoint = "/api/month"
    validate = staticmethod(validate)

    def __init__(self, port=0):
        super().__init__(month, port)


def serve(port):
    with Worlds(port) as world:
        print(world.url, flush=True)
        try:
            world.serve_forever()
        except KeyboardInterrupt:
            pass
