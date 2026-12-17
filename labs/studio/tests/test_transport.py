"""Exercise the Studio endpoint without a browser."""
from http.client import HTTPConnection
from threading import Thread

from winnilab import bundle
from winnilab_studio.experiment import full_grid, sweep
from winnilab_studio.server import Studio


def test_only_validated_settings_can_reach_the_runner():
    with Studio() as lab:
        worker = Thread(target=lab.serve_forever, args=(0.01,))
        worker.start()

        def post(config, *, endpoint="/api/sweep", token=lab.token, origin="http://" + lab.host):
            conn = HTTPConnection(lab.host, timeout=5)
            try:
                conn.request("POST", endpoint, body=bundle.canonical(config),
                             headers={"Origin": origin, "Content-Type": "application/json",
                                      "X-Winnilab-Token": token})
                response = conn.getresponse()
                return response.status, response.read()
            finally:
                conn.close()

        try:
            selection = {**full_grid(), "services": ["workshop"], "delays": [50]}
            assert post(selection, token="incorrect")[0] == 403
            assert post(selection, origin="https://elsewhere.invalid")[0] == 403
            assert post(selection, endpoint="/api/run")[0] == 404
            assert post({**selection, "injected": "extra"})[0] == 400
            assert post({**selection, "delays": [False]})[0] == 400
            status, body = post(selection)
            assert status == 200 and bundle.decode(body) == sweep(**selection)
            assert lab.token.encode() not in body
        finally:
            lab.shutdown()
            worker.join()
