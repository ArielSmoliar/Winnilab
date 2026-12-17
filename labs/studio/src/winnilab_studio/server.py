"""Loopback browser transport for bounded experiments."""

from winnilab_lab.server import Lab
from .experiment import validate, sweep


class Studio(Lab):
    package = __package__
    resources = {"/": ("index.html", "text/html"),
                 "/studio.js": ("studio.js", "text/javascript"),
                 "/studio.css": ("studio.css", "text/css")}
    endpoint = "/api/sweep"
    validate = staticmethod(validate)

    def __init__(self, port=0):
        super().__init__(sweep, port)


def serve(port):
    with Studio(port) as lab:
        print(lab.url, flush=True)
        try:
            lab.serve_forever()
        except KeyboardInterrupt:
            pass
