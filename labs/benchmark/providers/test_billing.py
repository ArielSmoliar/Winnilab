"""A returned response must be priced before more work may be dispatched."""
from types import SimpleNamespace

import pytest

from labs.benchmark.scenarios.contract import digest

from . import adapters, fixture, plan, report, runner


class Client:
    def __init__(self):
        self.requests = 0

    def with_options(self, **options):
        return SimpleNamespace(responses=self, messages=self)

    def create(self, **kwargs):
        self.requests += 1
        return SimpleNamespace(output_text="stop", content=[SimpleNamespace(type="text", text="stop")])


@pytest.mark.parametrize("error", [NotImplementedError, ValueError, TimeoutError])
def test_pricing_error_stops_journal_and_resume(tmp_path, error):
    folder = tmp_path / "run"
    settings = fixture.settings()
    settings.update(live=True, seed=digest(["price failure", "fixture"]))
    for index, pin in enumerate(settings["configs"]):
        pin["provider"] = ("openai", "anthropic")[index % 2]
    seal = plan.freeze(folder, **settings)
    client = Client()

    def price(response):
        raise error("sensitive pricing details")

    providers = {p["id"]: adapters.adapter(p, client, price) for p in settings["configs"]}
    approval = dict(commitment=seal, readiness_reviewed=True, holdout_approved=True,
                    limits=settings["limits"])
    opts = dict(live=True, providers=providers, approval=approval, max_jobs=5)
    with pytest.raises(ValueError, match="unverified price"):
        runner.run(folder, seal, **opts)
    assert client.requests == 1
    assert len(list(folder.glob("*.call"))) == 1
    assert not list(folder.glob("t-*.json"))
    assert (folder / "billing-dispute").read_bytes() == b"reconcile before continuing"
    with pytest.raises(ValueError, match="disputed"):
        runner.run(folder, seal, resume=True, **opts)
    with pytest.raises(ValueError, match="disputed"):
        runner.run(folder, seal, diagnostic_id="another-attempt", **opts)
    with pytest.raises(ValueError, match="disputed"):
        report.verify(folder, seal)
    assert client.requests == 1


@pytest.mark.parametrize("vendor", ["openai", "anthropic"])
def test_response_is_priced_even_if_it_has_no_action(vendor):
    client = Client()
    client.create = lambda **kw: SimpleNamespace(output_text=None, content=[])
    _, factory = adapters.adapter(dict(provider=vendor, model="local"), client, lambda response: 1)
    assert factory()({}) == (None, 1)
