# Winnilab — Reliability testing for AI agents

[![Winnilab](docs/images/winnilab.png)](https://winnilab.ariel-smoliar.chatgpt.site/)

[![Core CI](https://github.com/ArielSmoliar/Winnilab/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ArielSmoliar/Winnilab/actions/workflows/ci.yml?query=branch%3Amain)
[![Lab CI](https://github.com/ArielSmoliar/Winnilab/actions/workflows/portability.yml/badge.svg?branch=main)](https://github.com/ArielSmoliar/Winnilab/actions/workflows/portability.yml?query=branch%3Amain)
[![Python 3.12 / 3.13](https://img.shields.io/badge/Python-3.12%20%7C%203.13-1666D8)](#run-it-locally)
[![Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-0B806D)](LICENSE)
[![Open Winnilab in Hugging Face Spaces](https://huggingface.co/datasets/huggingface/badges/resolve/main/open-in-hf-spaces-md.svg)](https://huggingface.co/spaces/arielsmoliar/Winnilab)
[![Dataset on Hugging Face](https://huggingface.co/datasets/huggingface/badges/resolve/main/dataset-on-hf-md.svg)](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark)

**Find out how your AI agents fail before they reach production.**

Winnilab is an open-source discrete-event simulator and visual debugger for AI agents. Inject failures, replay decisions on a virtual clock, compare changes against the same events, and turn failures into reproducible regression tests.

[**Try the interactive demo →**](https://winnilab.ariel-smoliar.chatgpt.site/#checkout) · [Run locally](#run-it-locally) · [Test your agent](#bring-your-own-agent) · [Benchmark](#benchmark)

## Would you buy it again?

Your agent orders one camera. The store commits the purchase, but the reply is lost. The order lookup returns nothing. Should the agent buy again?

In the [browser playground](https://winnilab.ariel-smoliar.chatgpt.site/#checkout), compare three choices:

| Agent action | Simulated service outcome |
| --- | --- |
| Buy again | Two purchases — failure |
| Check the order again | One purchase — pass |
| Retry with duplicate protection | One purchase — pass |

The example is fictional, uses saved simulation outcomes, and requires no signup, API key or payment.

[![Reliability Studio compares a duplicate booking with its repaired policy](docs/images/m21-reliability.png)](https://winnilab.ariel-smoliar.chatgpt.site/demos/m21)

**The key idea:** an agent's answer is not the same as the state of the service it called. A successful-looking response can conceal a duplicate payment, unauthorized delivery or unconfirmed booking.

## Run it locally

### Reproduce the camera test

<!-- camera:start -->
**[Run in Python](https://winnilab.ariel-smoliar.chatgpt.site/#python)** · **[Test my agent](https://winnilab.ariel-smoliar.chatgpt.site/connect#camera-agent)**

The demo needs Python 3.12 or 3.13 and no packages, account or API key. Testing your own callback needs Python 3.13 and the extra connector install. Both use a fictional store.

[Download the camera ZIP](https://winnilab.ariel-smoliar.chatgpt.site/winnilab-camera.zip), extract the whole folder and open a terminal beside `camera.py`. Keep `src/` and `labs/` in place. If `ls` (Windows `dir`) doesn't show `camera.py`, open the inner `winnilab-camera` folder first.

Check `python3 --version`. On macOS or Linux use `python3`, `python3.13` or `python3.12`. On Windows replace `python3` with `py -3.13` or `py -3.12` throughout.

```sh
python3 camera.py
```

```text
Buy again: FAIL (R-1, R-2)
Check the order again: PASS (R-1)
Retry with duplicate protection: PASS (R-1)
```

The expected FAIL and two PASS results mean the demo succeeded (exit 0). Look for **Camera test complete. All three outcomes matched.**

Next, [save the case](https://winnilab.ariel-smoliar.chatgpt.site/demos/camera-replay.json) as `camera-replay.json` beside the script and run `python3 camera.py camera-replay.json`. Expect **Browser case verified. All three outcomes matched.** To experiment separately, run `python3 camera.py --stock 1`.
<!-- camera:end -->

### Install the core simulator

Use Python 3.12 or 3.13 on macOS or Linux. From a fresh terminal:

```sh
git clone https://github.com/ArielSmoliar/Winnilab.git
cd Winnilab
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
winnilab sample -o booking.local.json
winnilab replay booking.local.json
winnilab view booking.local.json
```

Open the loopback URL printed by the viewer. The expected `match: fail` reproduces a double-booking incident. Rewind to day 4, select **Shared**, and choose **Fork & compare** to inspect the repaired policy.

[Download the 0.1.0 core release](https://github.com/ArielSmoliar/Winnilab/releases/tag/v0.1.0) · [Release notes and platform limits](docs/release-notes.md) · [Offline sharing](docs/tutorials/05-offline.md)

## What you can test

| Capability | Example |
| --- | --- |
| Fault injection | Lost replies, delayed commits, stale reads and missed fault triggers |
| Time-travel debugging | Rewind to a checkpoint; inspect the first differing decision |
| Stateful verification | Compare receipts and service ledgers with the agent's reported outcome |
| Long-running and multi-agent workflows | Simulate permission changes, handoffs and concurrent work over virtual time |
| Regression testing | Export a reviewed case and rerun it with a candidate policy in CI |
| Trace-based experiments | Import sanitized OpenTelemetry, LangSmith or Langfuse exports and explore timing changes |

[Explore reliability examples](https://winnilab.ariel-smoliar.chatgpt.site/demos/m21) · [Replay a sanitized trace](https://winnilab.ariel-smoliar.chatgpt.site/trace) · [Agent Security Lab](https://winnilab.ariel-smoliar.chatgpt.site/agent-security)

## Bring your own agent

Use your own trusted Python callback or a compatible agent with configurable tools or an HTTP endpoint. The optional connector labs require Python 3.13.

- [Test a Python shopper](labs/bring/SHOPPING.md)
- [Connect a reservation agent](docs/tutorials/13-connect.md)
- [Run a fault-injection regression in CI](labs/bring/CAMERA_CI.md)
- [Control tests through CLI or local MCP](labs/bring/RUNNER.md)

Winnilab includes limited, scripted examples for **Google ADK, OpenAI Agents SDK, Anthropic Messages, LangGraph and MCP**. See the [adapter contracts](labs/bring/README.md) and [compatibility matrix](labs/compatibility/README.md) for supported configurations and constraints. These examples do not establish compatibility with every agent or live provider workflow.

Winnilab imports trusted Python code in your process; it is not a sandbox for untrusted code. Use isolated environments, fictional data and no production credentials.

## Test my real agent

[Start the guided test](https://winnilab.ariel-smoliar.chatgpt.site/real-agent). Follow a shopper through a lost reply, a misleading lookup and a handoff. Compare the agent’s answer with the store’s receipts. Try the two fixes separately or together.

You can stay in the browser, test the `my_agent.py` you built earlier or connect your own offline Python checkout function. The [test kit](site/agent_kit/README.md) needs Python 3.12 or 3.13 and no extra packages. Open the before and after reports locally, then download a GitHub Actions workflow to repeat the checks. These four simulations test a single camera order with a sequential handoff.

## Explore agent workflows

| Guide | What you can test |
| --- | --- |
| [Connect any agent](https://winnilab.ariel-smoliar.chatgpt.site/connect-any) | Test fictional service outcomes with a local decision function, REST API, MCP tool or supported SDK adapter. [Connection kit](site/connect_kit/README.md). |
| [Compare my agents](https://winnilab.ariel-smoliar.chatgpt.site/compare-agents) | Compare recovery, unwanted effects, estimated costs and review time on the same cases. |
| [Test the winning setup on new cases](https://winnilab.ariel-smoliar.chatgpt.site/test-winner) | Keep the team fixed; compare duplicate protection after a delayed fictional $48 refund record, starting from practice or your previous comparison. |
| [Production trace to executable simulation](https://winnilab.ariel-smoliar.chatgpt.site/simulation) | Compare five retry strategies across four scenarios; export an offline regression. Service effects require separate evidence. |
| [Simulate my production environment](https://winnilab.ariel-smoliar.chatgpt.site/production) | Replay sanitized or fictional queue workloads; explore coverage, handoffs and staffing with assumed AI performance. |
| [Enterprise Agent Economics](https://winnilab.ariel-smoliar.chatgpt.site/economics) | Explore illustrative cost, capacity and outcome assumptions. |
| [Optimize my agent architecture](https://winnilab.ariel-smoliar.chatgpt.site/optimize) | Compare hypothetical model teams, costs and service targets under simulated demand. |

The full walkthroughs, assumptions and limits are in the [detailed catalog](README-catalog.md) and [site guide](site/README.md).

## Benchmark

[**Explore the Winnilab Agent Benchmark on Hugging Face**](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark)

A suite of stateful reliability cases checks purchases, reservations, refunds, permissions and other simulated service outcomes. The published scripted benchmark release, [v1.3](https://github.com/ArielSmoliar/Winnilab/releases/tag/benchmark-v1.3), includes two scripted policy comparisons across 50 assigned cases each (100 paired records, including eight unsupported entries). Compare completion and unwanted effects rather than relying on the agent's answer alone.

| Example | What to try |
| --- | --- |
| [Compare agent updates](https://arielsmoliar-winnilab.static.hf.space/compare.html) | Identify a fix that eliminates duplicates without introducing a delivery regression |
| [Test your evaluator](https://arielsmoliar-winnilab.static.hf.space/evaluator.html) | Compare scoring rules using 48 scripted controls |
| [Reproduce an offline comparison](labs/benchmark/comparisons/README.md) | Export JSON and JUnit from a matched simulation |

The separate [consumer app benchmark v3](https://winnilab.ariel-smoliar.chatgpt.site/benchmark#v3) compares four app configurations on 1,200 simulated orders. Its scoring includes duplicate-effect penalties; buyer requests and visible-text efficiency are reported separately. Actual provider usage is unknown. [Download the v3 batches](https://winnilab.ariel-smoliar.chatgpt.site/gear-desk-v3.csv) and see the [full catalog](README-catalog.md#consumer-app-benchmark-v3). These results are specific to the tested configurations and tasks.

The [exploratory camera study](docs/benchmark.md) separately reports 84 assignments across seven agent configurations. It is a small, exploratory comparison on one task with different runtimes and configurations, not a model leaderboard. Scripted benchmark results are not live-model results; independent reproduction remains open.

## What we test

[Explore the 292-case compatibility matrix](https://winnilab.ariel-smoliar.chatgpt.site/demos/m6-matrix) · [Run the checks](labs/compatibility/README.md)

The published compatibility matrix combines 48 scripted SDK cases, 216 fictional personal-agent configurations and 28 synthetic protocol checks. Passing a replay test can mean that a deliberately unsafe outcome was reproduced.

<a name="optimize-my-agent-architecture"></a>
<a name="connect-any-agent"></a>
<a name="simulate-my-production-environment"></a>
<a name="enterprise-agent-economics"></a>
<a name="compare-my-agents"></a>
<a name="test-the-winning-setup-on-new-cases"></a>
<a name="production-trace-to-executable-simulation"></a>
<a name="consumer-app-benchmark-v3"></a>
<a name="earlier-camera-study"></a>
<a name="new-to-agents"></a>
<a name="bring-your-own-workflow"></a>
<a name="swarm-lab"></a>
<a name="production-trace-import"></a>
<a name="running-a-swarm-of-coding-agents"></a>
<a name="run-the-same-test-in-python"></a>
<a name="keep-testing"></a>
<a name="what-did-seven-agent-configurations-do-after-a-timeout"></a>
<a name="whats-in-the-repository"></a>
<a name="test-the-same-month-under-three-policies"></a>
<a name="did-the-fault-actually-fire"></a>
<a name="did-the-retry-book-a-second-seat"></a>
<a name="what-happens-when-a-budget-freezes-mid-order"></a>
<a name="run-inspect-and-share-a-fix"></a>
<a name="invitation-for-teams-with-an-existing-agent"></a>
<a name="both-agents-passed-why-did-the-customer-get-96"></a>
<a name="which-retry-took-the-extra-camera"></a>
<a name="did-the-timeout-hide-a-second-refund"></a>
<a name="why-did-mayas-assistant-spend-420"></a>
<a name="can-your-coding-assistant-reproduce-the-same-failure"></a>
<a name="what-did-the-service-actually-do"></a>
<a name="would-your-agent-book-twice"></a>
<a name="does-the-fix-hold-up"></a>
<a name="one-confirmation-two-hotel-rooms"></a>
<a name="would-the-fix-still-work-one-millisecond-later"></a>
<a name="did-the-customer-get-refunded-twice"></a>
<a name="find-the-failure-that-happens-after-success"></a>
<a name="what-if-the-user-changes-their-mind"></a>
<a name="compare-and-verify-repairs"></a>
<a name="reconcile-another-workflow"></a>

## Documentation and examples

- [Tutorials and beginner playground](https://winnilab.ariel-smoliar.chatgpt.site/#tutorials)
- [Full demo catalog and milestone guides](docs/demos/README.md)
- [Detailed original README catalog](README-catalog.md) — includes all prior walkthroughs and headings
- [Scenario and run format](docs/run-format.md)
- [Roadmap](ROADMAP.md)

## Help test Winnilab

We are looking for three independent teams to test Winnilab with existing agent applications. Try a fictional workload, share where setup gets difficult, and — if it fits your workflow — rerun a regression after an agent change.

[Volunteer for the pilot](https://github.com/ArielSmoliar/Winnilab/issues/12) · [Independent validation](labs/validation/README.md) · [Contributing guide](CONTRIBUTING.md) · [First-use feedback](https://winnilab.ariel-smoliar.chatgpt.site/test)

If Winnilab is useful to you, consider starring the repository.

## Project status

Early-stage research and developer tooling. No production-readiness or model-ranking claims are made. See the [core release limitations](docs/release-notes.md) and [benchmark methodology](docs/benchmark.md).

[Apache 2.0](LICENSE) · *Meet Winni, the Cavapoo behind our name and logo.*
