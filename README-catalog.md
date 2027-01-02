# Winnilab — detailed demo catalog

For the streamlined quickstart, see [README.md](README.md). This catalog preserves the full walkthroughs and links from the current main README.

[![Winnilab · A playground for AI agents](docs/images/winnilab.png)](https://winnilab.ariel-smoliar.chatgpt.site/)

[![Open Winnilab in Hugging Face Spaces](https://huggingface.co/datasets/huggingface/badges/resolve/main/open-in-hf-spaces-md.svg)](https://huggingface.co/spaces/arielsmoliar/Winnilab)
[![View the Winnilab dataset on Hugging Face](https://huggingface.co/datasets/huggingface/badges/resolve/main/dataset-on-hf-md.svg)](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark)

**Winnilab is an open-source simulator and visual debugger for AI agents.** Run weeks of activity on a virtual clock, trace a failure back to an earlier decision, then test a change against the same events.

[Open the playground](https://winnilab.ariel-smoliar.chatgpt.site/) · [Browse 27 tutorials](https://winnilab.ariel-smoliar.chatgpt.site/#tutorials) · [Test your agent](https://winnilab.ariel-smoliar.chatgpt.site/connect#camera-agent) · [Compare agent results](https://winnilab.ariel-smoliar.chatgpt.site/benchmark)

## New to agents?

[Build your first agent](https://winnilab.ariel-smoliar.chatgpt.site/build) in seven browser steps. Teach a shopper to buy one camera within a budget. Choose its tools, watch a checkout, and fix a rule that can buy twice when a receipt goes missing.

No setup or API key is required. After four checks pass, try your own prices and download a standalone Python agent with its own simulated shop. Use the planning worksheet to sketch your next project.

Next, [connect your shopper to an LLM](https://winnilab.ariel-smoliar.chatgpt.site/llm). Use the shopper you just built, import its original Python file, or start with Scout. Ask for a travel camera, inspect the model’s reply, then see what happens when the store loses the receipt. The browser version downloads about 400 MB on request and runs locally without an API key. A separate optional Python project uses the paid OpenAI API.

[Test your agent in Winnilab](https://winnilab.ariel-smoliar.chatgpt.site/llm#test). Set an expected answer, check the price limit and compare receipts when the first reply disappears. Continue from the LLM lesson to keep your shopper connected, or try a recorded answer without a download. Save the results as JSON.

[Deploy your agent](https://winnilab.ariel-smoliar.chatgpt.site/deploy) as a public GitHub Pages demo. Bring your passing report or start with Scout. Preview one downloadable HTML file, publish it and repeat the missing-receipt check on your live URL. [Try the published shopper](https://winnilab.ariel-smoliar.chatgpt.site/shopper). Recommendations run on each visitor’s device and checkout stays simulated.

[Monitor and improve your agent](https://winnilab.ariel-smoliar.chatgpt.site/monitor). Collect feedback codes visitors choose to share or practice with fictional replies. Compare ratings, wait times and errors, change one behavior, test the updated shopper and check whether the next group had a better experience.

## Optimize my agent architecture

[Find a team for your workload](https://winnilab.ariel-smoliar.chatgpt.site/optimize). Start with a support desk, a help desk or an invoice queue. Set your budget, deadline and success goal. See when one model is enough and when to send harder requests to a second model or a person.

Compare the lowest cost, fastest time to goal and most requests resolved on time. Try a rush and a higher need for help, then search for a team that meets your goals on all four simulated days. Download a pilot brief or save a plan to reopen. The eight-step guide runs locally in your browser with fictional, editable model estimates. [See the search assumptions](site/README.md#optimize-my-agent-architecture).

## Connect any agent

[Start the connection guide](https://winnilab.ariel-smoliar.chatgpt.site/connect-any). Give Winni a fictional refund, reservation or reminder. Find out why the same timeout can mean two different things. Try a change and compare the agent’s replies with what the service recorded. Practice runs need no installation or account.

Use the [connection kit](site/connect_kit/README.md) to run the same four cases on your computer with Python, a local REST API, an MCP decision tool, LangGraph, OpenAI Agents SDK, Google ADK or CrewAI. Your agent must accept a decision request and return one proposed action at a time. Use a trusted test copy without live tools or keys. Open the small action reports in your browser to inspect and compare them.

## Simulate my production environment

[Replay two work shifts](https://winnilab.ariel-smoliar.chatgpt.site/production). Could AI help your team meet a time goal? Walk through eight steps with Winni’s fictional support queue or a sanitized CSV that stays in your browser. Use the earlier shift’s work times to replay the later arrivals, then reveal the recorded results. Try a slower shift to see when to question the model.

Experiment with AI coverage, handoffs, staffing and costs. Stress the plan with a rush and download a pilot brief. The model assumes a single queue with one type of work and two complete eight-hour shifts. It checks human service timing. AI performance remains an assumption. [See the CSV format and limits](site/README.md#simulate-my-production-environment).

## Enterprise Agent Economics

[Plan an agent rollout](https://winnilab.ariel-smoliar.chatgpt.site/economics). Start with a fictional support desk, invoice queue or IT desk. Set a daily goal, price each attempt and staff the review queue. Compare 100, 1,000 and 10,000 agents or test another size. Vary demand and failures, then save the assumptions and estimated payback for a pilot.

This browser model follows one working day. It counts completed outcomes, charges for idle capacity and keeps unserved work visible. The examples are illustrative. Check the inputs and results against historical days before making staffing or spending decisions.

## Test my real agent

[Start the guided test](https://winnilab.ariel-smoliar.chatgpt.site/real-agent). Follow a shopper through a lost reply, a misleading lookup and a handoff. Compare the agent’s answer with the store’s receipts. Try the two fixes separately or together.

You can stay in the browser, test the `my_agent.py` you built earlier or connect your own offline Python checkout function. The [test kit](site/agent_kit/README.md) needs Python 3.12 or 3.13 and no extra packages. Open the before and after reports locally, then download a GitHub Actions workflow to repeat the checks. These four simulations test a single camera order with a sequential handoff.

## Bring your own workflow

[Start the guided lab](https://winnilab.ariel-smoliar.chatgpt.site/workflow). Describe what your agent does in plain English, review the steps and run a batch. Try “10 orders arrive. An agent checks stock in 1 minute, then a person packs each order in 4 minutes.” Follow one order through the queue. Would a second packer help?

Change one setting, compare the two timelines and download both runs. The lab uses simple rules in your browser and needs no account or API key. The results depend on the times and assumptions you choose.

## Compare my agents

[Try a side-by-side comparison](https://winnilab.ariel-smoliar.chatgpt.site/compare-agents). Give two agents the same refunds, bookings and messages. See how one missed reply can produce two refunds, compare estimated costs and review time, and decide which agent handles each task. Start with practice agents or run [two Python decision functions locally](site/README.md#compare-my-agents). Download a decision brief and the results for each case.

## Test the winning setup on new cases

[Try the next guided test](https://winnilab.ariel-smoliar.chatgpt.site/test-winner). Keep your team fixed and see how a delayed record can turn one $48 refund into two. Compare the same requests with and without duplicate protection. Start with the practice team or continue from the last step of Compare my agents.

## Swarm Lab

[Build a simulated swarm](https://winnilab.ariel-smoliar.chatgpt.site/swarm) one step at a time. Start with four agents handling refunds. Split each request into three tasks and see what happens when the return window changes while agents are working. Compare private copies with a shared record.

For an enterprise exercise, pick invoice reconciliation, IT rollout or order fulfillment. Try up to 10,000 agents and 100,000 cases. Adjust arrival rates and staffing, inspect individual agents and export the results. The lab simulates work in your browser without connecting to any live business systems.

## Production trace import

[Replay a recorded run](https://winnilab.ariel-smoliar.chatgpt.site/trace). Follow a support agent through a timeout and a retry. Shorten one call, then see how the finish time depends on whether other calls wait for it. Save the experiment and reopen it in the same guide.

Bring a **sanitized** export from OpenTelemetry, LangSmith, Langfuse or Winnilab Studio, or use CSV or JSON. The guide includes a [small Python recorder](site/playground/record_trace.py) for a local test. Files stay in the browser. The simulation changes timing only. Use independent service records to verify real effects such as refunds.

## Production trace to executable simulation

[Investigate a double refund](https://winnilab.ariel-smoliar.chatgpt.site/simulation). A customer requests $48. The agent times out, tries again and sees success. Step through the store’s records to see how $96 arrived, then test five recovery strategies against four scenarios.

Bring a sanitized trace in any of the formats above. Select a timeout and successful retry of one refund, order, booking or message. For refunds, you can match a separate complete service record using the [two-attempt OpenTelemetry format](labs/evidence/INCIDENT.md). Without that record, service effects are assumptions.

Save a JSON simulation to reopen in the guide. Optionally download the standalone test and run `node check-retry.cjs` offline. Each scenario must produce one effect and confirm it by the deadline. To test another saved configuration, run `node check-retry.cjs winnilab-retry.json`. These checks exercise the simulation. Verify your agent and service separately before release.

## Running a swarm of coding agents?

[Open the PR Review Lab](https://winnilab.ariel-smoliar.chatgpt.site/pr-review). Set the number of coding agents and human reviewers. Replay 24 sample pull requests or enter your own anonymous timings. Compare code alone, a summary and a review brief. Try taking the oldest PR first, matching code areas or prioritizing shorter checks.

Follow one PR to see where it waited, then download the comparison. The lab runs in your tab without repository access. Its timing estimates depend on your assumptions and keep code checks unchanged.

## Would you buy it again?

You ask an agent to buy one camera. The store never replies. Your order history looks empty.

Try the camera checkout in [the playground](https://winnilab.ariel-smoliar.chatgpt.site/#checkout) or on [Hugging Face Spaces](https://huggingface.co/spaces/arielsmoliar/Winnilab). Choose **Buy again**, then **Check the order again**. Compare the receipts. Choose **Retry with duplicate protection** to see what changes when the store recognizes the original order. Each choice starts at the same point in a saved simulation. No sign-in, code, or payment is needed.

Try another failure in the [hotel booking simulator](https://winnilab.ariel-smoliar.chatgpt.site/hotel) or [budget email exercise](https://winnilab.ariel-smoliar.chatgpt.site/play#mail).

### Run the same test in Python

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

Ready to test your code? [Connect a Python shopper](labs/bring/SHOPPING.md) and [make CI catch a repeat purchase](labs/bring/CAMERA_CI.md).

The downloaded case contains the same three outcomes for every visitor. It does not record your clicks. The verifier checks all three outcomes against fresh simulations, including the failure.

The stock experiment leaves the starter and the verification file unchanged. With one camera left the retry still makes two checkout attempts, but stock runs out after one purchase. With four in stock it buys twice. Checking again makes just one checkout attempt. Duplicate protection returns the same receipt for both attempts.

If the starter itself changed, extract a fresh ZIP into a new folder. For a modified verification file, download the original case again.

[Test a reservation agent with Python](https://winnilab.ariel-smoliar.chatgpt.site/connect#your-agent) · Try the lost hotel confirmation locally without API keys or connect an existing reservation app. [Try the shopping adapter](https://winnilab.ariel-smoliar.chatgpt.site/connect#shopping-adapter) to see how one camera maps to a ferry seat and how the shopper finds the original receipt after a lost reply. This example assumes order history is up to date.

## Keep testing

**[M24 · Agent Security Lab](https://github.com/ArielSmoliar/Winnilab/releases/tag/m24) is available.** [Download the offline starter](https://github.com/ArielSmoliar/Winnilab/releases/download/m24/winnilab-starter.zip) or follow the [Finance walkthrough](https://winnilab.ariel-smoliar.chatgpt.site/agent-security). [Independent validation](https://github.com/ArielSmoliar/Winnilab/issues/28) remains open.

[Private study worksheet](docs/camera-first-use.md) · [First-time tester brief](https://winnilab.ariel-smoliar.chatgpt.site/test) · [Private feedback](https://arielsmoliar.github.io/Winnilab/study.html#feedback) · [Grok Bot debugger](https://winnilab.ariel-smoliar.chatgpt.site/grok-bot) · [Tutorial 27](https://winnilab.ariel-smoliar.chatgpt.site/agent-security)

## Consumer app benchmark v3

[Benchmark v3](https://winnilab.ariel-smoliar.chatgpt.site/benchmark#v3) tested four apps on the same 1,200 simulated orders across purchases, bookings, refunds and cancellations. Each correct resolution earns one point, each duplicated row scores −2 in total, and other outcomes earn zero.

| App | Correct out of 300 | Duplicate rows | Extra buyer requests | Score |
| --- | ---: | ---: | ---: | ---: |
| Claude Duet | 300 | 0 | 0 | 100% |
| ChatGPT Dot | 270 | 0 | 0 | 90% |
| Meta Muse | 234 | 8 | 8 | 72.67% |
| Grok Bot | 220 | 76 | 95 | 22.67% |

Simulated buyer requests are separate from human permission prompts. The [efficiency comparison](https://winnilab.ariel-smoliar.chatgpt.site/benchmark#efficiency) counts visible text with a shared tokenizer. Actual provider usage is unknown. [Download the 60 v3 batches](https://winnilab.ariel-smoliar.chatgpt.site/gear-desk-v3.csv).

[Benchmark v2](https://winnilab.ariel-smoliar.chatgpt.site/benchmark#v2) and the [separate 960-order reliability study](https://winnilab.ariel-smoliar.chatgpt.site/benchmark#reliability) remain available with their [aggregate results](https://winnilab.ariel-smoliar.chatgpt.site/consumer-results.json). Neither contributes to the v3 scores.

## Earlier camera study

Across 84 fictional orders, 38 returned a misleading empty lookup. Of those, 10 ended in a second purchase, 21 stopped without confirmation and 7 recovered the original receipt. Compare Grok Bot, GPT-5.4 mini, GPT-6.3 Astra, Gemini 4 Neon, Muse, Claude Sonnet 5.5 and Claude Opus 5.5. The results describe these configurations on one task.

The [Winnilab Agent Benchmark on Hugging Face](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark) includes aggregate counts for the seven configurations. Two separate tables pair 50 public simulation cases with 130 scripted results.

**Benchmark v1.3 · Would you ship this change?** · [Compare updates](https://arielsmoliar-winnilab.static.hf.space/compare.html) · [Run your own Python agents](labs/benchmark/comparisons/README.md) · [100 paired records](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark/viewer/agent_comparisons/rehearsal) · [Offline ZIP](https://github.com/ArielSmoliar/Winnilab/releases/download/benchmark-v1.3/winnilab-benchmark-v1.3.zip)

**Benchmark v1.2 · Test your evaluator** · [Try five scoring rules](https://arielsmoliar-winnilab.static.hf.space/evaluator.html) · [Run your own Python evaluator](labs/benchmark/evaluators/README.md) · [48 verified controls](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark/viewer/evaluator_controls/rehearsal) · [Offline release](https://github.com/ArielSmoliar/Winnilab/releases/tag/benchmark-v1.2)

**Benchmark v1.1** · [Camera checkout](https://arielsmoliar-winnilab.static.hf.space/replays/shopping.html) · [Room reservation](https://arielsmoliar-winnilab.static.hf.space/replays/reservations.html) · [Late bookings and expired keys](https://arielsmoliar-winnilab.static.hf.space/replays/timing.html) · [Verify a replay in CI](labs/benchmark/dataset/README.md#verify-a-replay-in-ci)

[Explore the camera results](https://winnilab.ariel-smoliar.chatgpt.site/benchmark#cameras) · [Read the camera study method and limitations](docs/benchmark.md) · [Review the four M26 measures](ROADMAP.md#agent-benchmark-dimensions)

## What’s in the repository?

[Milestones 1–22](docs/demos/README.md#demo-at-every-milestone) ship in one checkout. `pip install .` installs the core debugger. Choose an [optional lab](labs/README.md) to run your own experiments.

<p align="center">
  <strong><a href="https://winnilab.ariel-smoliar.chatgpt.site/#checkout">Try the camera test</a></strong> &nbsp;·&nbsp;
  <a href="https://winnilab.ariel-smoliar.chatgpt.site/#python">Run in Python</a> &nbsp;·&nbsp;
  <a href="https://winnilab.ariel-smoliar.chatgpt.site/#tutorials">Tutorials</a> &nbsp;·&nbsp;
  <a href="https://winnilab.ariel-smoliar.chatgpt.site/demos/m6-matrix">Test matrix</a> &nbsp;·&nbsp;
  <a href="https://winnilab.ariel-smoliar.chatgpt.site/demos/m10">Regression Studio</a> &nbsp;·&nbsp;
  <a href="https://winnilab.ariel-smoliar.chatgpt.site/demos/m11">Agent Connect</a> &nbsp;·&nbsp;
  <a href="https://winnilab.ariel-smoliar.chatgpt.site/demos/m12">Service Lab</a> &nbsp;·&nbsp;
  <a href="https://winnilab.ariel-smoliar.chatgpt.site/demos/m13">Incident Lab</a> &nbsp;·&nbsp;
  <a href="https://winnilab.ariel-smoliar.chatgpt.site/demos/m14">Fork Lab</a> &nbsp;·&nbsp;
  <a href="https://winnilab.ariel-smoliar.chatgpt.site/demos/m141">Team Lab</a> &nbsp;·&nbsp;
  <a href="docs/benchmark.md">Agent results</a> &nbsp;·&nbsp;
  <a href="ROADMAP.md">Roadmap</a> &nbsp;·&nbsp;
  <a href="CONTRIBUTING.md">Contribute</a>
</p>

<p align="center">
  <a href="https://github.com/ArielSmoliar/Winnilab/actions/workflows/ci.yml?query=branch%3Amain"><img src="https://github.com/ArielSmoliar/Winnilab/actions/workflows/ci.yml/badge.svg?branch=main" alt="Core CI on main"></a>
  <a href="https://github.com/ArielSmoliar/Winnilab/actions/workflows/portability.yml?query=branch%3Amain"><img src="https://github.com/ArielSmoliar/Winnilab/actions/workflows/portability.yml/badge.svg?branch=main" alt="Lab CI on main"></a>
  <a href="#run-it-locally"><img src="https://img.shields.io/badge/Python-3.12%20%7C%203.13-1666D8" alt="Core tested on Python 3.12 and 3.13"></a>
  <a href="#what-we-test"><img src="https://img.shields.io/badge/test%20matrix-292%20cases-1666D8" alt="292 test cases"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache%202.0-0B806D" alt="Apache 2.0 license"></a>
</p>

New to Winnilab? [Take a short first-use test](https://winnilab.ariel-smoliar.chatgpt.site/test) on your phone or computer. You can also try the optional Python exercise.

- [Debug the Grok Bot checkout](https://winnilab.ariel-smoliar.chatgpt.site/grok-bot) or [open the offline debugger](labs/security/DEBUGGER.md). The repairs are scripted simulations.
- [Try a budget email](https://winnilab.ariel-smoliar.chatgpt.site/play#mail) or [reverse two orders](https://winnilab.ariel-smoliar.chatgpt.site/play#orders). Run `python3 play.py` for five checks. [Change the budget](docs/quickstart.md).
- [Follow Tutorial 27](docs/tutorials/27-agent-security.md), [check a regression offline](labs/security/CLI.md), [connect your own agent](docs/tutorials/13-connect.md) or [set up a Grok Bot trial](docs/grok-bot.md).
- [M24 release notes and checks](docs/m24-release.md) · [M24 implementation](https://github.com/ArielSmoliar/Winnilab/pull/26) · [Quick replay](https://winnilab.ariel-smoliar.chatgpt.site/demos/m24-fork) · [Email decisions](labs/security/REVIEW.md) · [Procurement](labs/enterprise/CONCURRENT.md)

### Test the same month under three policies

From the full checkout, run `python3 labs/security/month.py matrix`. Compare two policies that both deliver twice. Only the permissive one leaks a workbook. The block-all policy misses both summaries. A missed trigger leaves the safety check inconclusive.

[Edit the scenario](labs/security/fixtures/month.json) · [Follow the eight events](labs/security/MONTH.md) · [Inspect the three ledgers](docs/demos/m24-month.json)

Run `python3 labs/security/metrics.py matrix` to [compare safety and completion](labs/security/METRICS.md). Both guarded and block-all stop five unsafe proposals. Only guarded delivers both required summaries.

Run `python3 labs/security/reconcile.py matrix` to [trace a receipt back to its authority](labs/security/RECONCILE.md). Compare a timeout with a successful delivery, a claimed success with no receipt and a delivery to the wrong person.

## Did the fault actually fire?

A passing booking count can hide an untested retry. Try the same fault on the first and second attempts. Inspect the trigger time, compare the final ledger and see why a missed fault makes a test inconclusive.

[Open Validation Lab](https://winnilab.ariel-smoliar.chatgpt.site/demos/m22) · [Tutorial 26](https://winnilab.ariel-smoliar.chatgpt.site/validation) · [Rehearsal results](docs/demos/m22-results.md)

[![Validation Lab compares a lost reply with normal service delivery](docs/images/m22-validation.png)](https://winnilab.ariel-smoliar.chatgpt.site/demos/m22)

**Independent validation is open.** We’re looking for engineers with existing Google ADK and second-framework agents. [Volunteer](https://github.com/ArielSmoliar/Winnilab/issues/12) or [read the private trial instructions](labs/validation/README.md). Keep your code and evidence private.

## Did the retry book a second seat?

The agent gets a timeout. Its lookup finds receipt R-1, but it retries anyway. In Reliability Studio you can inspect both bookings, fork at the lookup and save the corrected run as a regression. The public demo uses recorded SDK examples. Run the local Studio to exercise your own compatible agent.

[Open Reliability Studio](https://winnilab.ariel-smoliar.chatgpt.site/demos/m21) · [Tutorial 25](https://winnilab.ariel-smoliar.chatgpt.site/reliability) · [Connect your agent](docs/tutorials/25-reliability.md)

[![Reliability Studio compares the duplicate booking with the corrected agent](docs/images/m21-reliability.png)](https://winnilab.ariel-smoliar.chatgpt.site/demos/m21)

## What happens when a budget freezes mid-order?

Finance freezes spending on day 8. Procurement has already sent a $1,200 order. A later supplier reply triggers a duplicate. Replaying the same month with fresh approvals and stable order keys prevents both problems, but the monitors arrive late.

[Open Enterprise Lab](https://winnilab.ariel-smoliar.chatgpt.site/demos/m20) · [Tutorial 24](https://winnilab.ariel-smoliar.chatgpt.site/enterprise) · [Model and checks](labs/enterprise/README.md)

[![Enterprise Lab shows how a month of approvals and supplier delays affects deliveries](docs/images/m20-enterprise.png)](https://winnilab.ariel-smoliar.chatgpt.site/demos/m20)

Explore two related questions in [Delegation Lab](https://winnilab.ariel-smoliar.chatgpt.site/demos/m19) and [Poppy Lab](https://winnilab.ariel-smoliar.chatgpt.site/demos/m18). Can a delegate spend after the original permission is revoked? Did the customer approve the new price? Poppy coverage uses a scripted peer. Independent interoperability is still open.

## Run, inspect and share a fix

[Open workspace](https://winnilab.ariel-smoliar.chatgpt.site/demos/m16) · [Tutorial 21](https://winnilab.ariel-smoliar.chatgpt.site/workspace) · [Download a regression](docs/demos/m16.json)

Run a policy against a simulated inventory, rewind to the lookup and compare the repair. The same file opens in the browser for review and replays locally for a CI check.

[![Winnilab Workspace shows the checkout that disappeared after a policy change](docs/images/m16-workspace.png)](https://winnilab.ariel-smoliar.chatgpt.site/demos/m16)

## Invitation for teams with an existing agent

[We’re looking for three independent teams](https://github.com/ArielSmoliar/Winnilab/issues/12) to test an existing reservation agent with fictional data. Tell us where setup stalls. If you add the regression to CI, try it again after a code change. Participation is voluntary. Keep your code, logs and worksheet private.

[Volunteer on GitHub](https://github.com/ArielSmoliar/Winnilab/issues/new?template=adoption.yml) · [Try the pilot worksheet](https://winnilab.ariel-smoliar.chatgpt.site/pilot) · [Pilot guide](labs/pilot/README.md)

## Both agents passed. Why did the customer get $96?

Support and Billing each processed a $48 refund. Trace their first conflicting decisions, fork from the handoff and test a shared key across 196 message orderings. The [optional refund lab](labs/regression/README.md#team-lab) runs the same experiment locally.

[Open Team Lab](https://winnilab.ariel-smoliar.chatgpt.site/demos/m141) · [Tutorial 19](https://winnilab.ariel-smoliar.chatgpt.site/team) · [Results](docs/demos/m141-results.md)

[![Support and Billing choose different keys at steps 3 and 4. Each passes its own test while the team pays twice.](docs/images/m141-team.png)](https://winnilab.ariel-smoliar.chatgpt.site/demos/m141)

## Which retry took the extra camera?

Two customers ordered one camera each. The assistant kept two receipts, but the rental desk handed out three cameras. Rewind to the first lookup, change one order’s recovery policy and see why the next customer gets a different receipt.

[Open Fork Lab](https://winnilab.ariel-smoliar.chatgpt.site/demos/m14) · [Tutorial 18](https://winnilab.ariel-smoliar.chatgpt.site/forks) · [Build your own case](labs/bring/FORKING.md) · [Results](docs/demos/m14-results.md)

[![Fork Lab compares three checkouts with two and identifies the unmatched retry](docs/images/m14-forks.png)](https://winnilab.ariel-smoliar.chatgpt.site/demos/m14)

## Did the timeout hide a second refund?

The caller got one receipt. The service credited $96 for a $48 request. Follow each OpenTelemetry span to the credit it produced. Remove the ledger to see which conclusions still hold, then test a one-millisecond change in the simulated retry policy.

[Open Incident Lab](https://winnilab.ariel-smoliar.chatgpt.site/demos/m13) · [Tutorial 17](https://winnilab.ariel-smoliar.chatgpt.site/incident) · [Map your trace](labs/evidence/INCIDENT.md) · [Results](docs/demos/m13-results.md)

![Incident Lab links the timed-out original request to a second $48 credit at 560 ms](docs/images/m13-incident.png)

## Why did Maya’s assistant spend $420?

Maya withdrew travel approval on day 8. Sixteen days later her assistant bought a replacement flight. Compare remembered permission with the user’s actual decision, rewind to day 8 and see what two different policies change.

[Explore Living Worlds](https://winnilab.ariel-smoliar.chatgpt.site/demos/m122) · [Tutorial 16](https://winnilab.ariel-smoliar.chatgpt.site/living) · [100 synthetic months](docs/demos/m122-results.md) · [Connect a policy](labs/bring/WORLD.md)

![Living Worlds traces a day-24 purchase to a lost notification on day 8](docs/images/m122-living.png)

## Can your coding assistant reproduce the same failure?

A lost checkout reply leaves a camera rental agent with a choice. Retry or look up the receipt? Download a regression and run it with either the CLI or a local MCP client.

[Open Test Runner](https://winnilab.ariel-smoliar.chatgpt.site/demos/m121) · [Tutorial 15](https://winnilab.ariel-smoliar.chatgpt.site/runner) · [Tool reference](labs/bring/RUNNER.md) · [Results](docs/demos/m121-results.md)

## What did the service actually do?

One customer asks for a camera. The rental counter saves the order and loses the confirmation. A retry takes a second camera. Compare both ledgers over local HTTP and MCP, switch to a library, then define your own inventory in JSON.

[Open Service Lab](https://winnilab.ariel-smoliar.chatgpt.site/demos/m12) · [Beginner tutorial](https://winnilab.ariel-smoliar.chatgpt.site/services) · [Configure a service](labs/bring/services) · [Connect a client](labs/bring/TRANSPORTS.md) · [Results](docs/demos/m12-results.md)

![Camera rental showing the duplicate debit and identical HTTP and MCP ledgers](docs/images/m12-services.png)

## Would your agent book twice?

A ferry books one seat. Its reply arrives a millisecond past the deadline. The original app books again, even though it found the first receipt. Switch between **100 ms** and **101 ms** in [Agent Connect](https://winnilab.ariel-smoliar.chatgpt.site/demos/m11) to see the difference.

Run `winnilab-connect init desk:run` with your own module and function to generate a test configuration. Enter the order once and point a compatible Python application at the local HTTP service. The application decides whether to retry. The demo uses saved runs from Google ADK, the OpenAI Agents SDK and Anthropic Messages with scripted model turns.

[Try the demo](https://winnilab.ariel-smoliar.chatgpt.site/demos/m11) · [Beginner tutorial](https://winnilab.ariel-smoliar.chatgpt.site/connect) · [Connect your project](docs/tutorials/13-connect.md#5-point-the-test-at-your-own-project) · [Results and limits](docs/demos/m11-results.md)

![Ferry ledger and event timeline comparing two retry policies](docs/images/m11-connect.png)

## Does the fix hold up?

A hotel stops charging twice, but still accepts a price increase without asking the user. Compare the quick fix with the full policy across seven scenarios, then download a small failing test and try your own decision. Five starter projects cover Poppy, Muse-style personal agents, Google ADK, OpenAI Agents SDK and Anthropic Messages.

[Open Regression Studio](https://winnilab.ariel-smoliar.chatgpt.site/demos/m10) · [Tutorial 12](https://winnilab.ariel-smoliar.chatgpt.site/suite) · [Try a starter](labs/bring/STARTER.md) · [Inspect 35 cases](docs/demos/m10-results.md)

![The quick fix recovers one receipt, but five Poppy decision tests still fail.](docs/images/m10-studio.png)

## Bring your own agent

A hotel lost a confirmation. The personal agent retried, and the customer was charged $396 for a $198 room. See exactly when a second booking appears. Then replace either side with your own Python policy.

Compare selected **Poppy** decisions, simulate a **Muse-style** month, or map two tools through **Google ADK**, **OpenAI Agents SDK** and **Anthropic Messages**. The browser shows 35 saved comparisons. Python runs the SDKs locally with scripted responses. The personal agent is fictional and the Poppy tests cover selected application rules.

[Open agent lab](https://winnilab.ariel-smoliar.chatgpt.site/demos/m9) · [Tutorial 11](https://winnilab.ariel-smoliar.chatgpt.site/bring) · [Connect your code](labs/bring/README.md) · [See all 70 runs](docs/demos/m9-results.md)

![At 220 ms the baseline books HH-832 and the candidate recovers HH-831.](docs/images/m9-agents.png)

## One confirmation. Two hotel rooms.

On day 21, Maya gets one receipt. The hotel holds two $198 rooms. A worker crashed after the hotel accepted the booking, and its replacement retried with a different key. The clue is in a handoff **17 days earlier**.

[Open the debugger](https://winnilab.ariel-smoliar.chatgpt.site/demos/m3) or [download it](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m3.html) for offline use. Choose **Rewind to day 4**, then **Compare saved fork**. Keeping the original key brings the hotel back to one room, even though the agent still makes two calls.

![The debugger compares a failed two-room booking with a one-room fork and highlights the changed key at event 6.](docs/images/replay.png)

The browser demos work offline with fictional data. No API key is needed. [Run the Python engine](#run-it-locally) to generate a new fork.

## Would the fix still work one millisecond later?

A refund appears twice. The service can only narrow the original arrival to 350–590 ms. Check all 241 possibilities, inspect the exact moment a retry key expires and compare two ways to prevent the duplicate. Export the evidence for a teammate to verify independently.

[Open Evidence Lab](https://winnilab.ariel-smoliar.chatgpt.site/demos/m8) · [Tutorial 10](https://winnilab.ariel-smoliar.chatgpt.site/evidence) · [Bring two records](https://github.com/ArielSmoliar/Winnilab/tree/main/labs/evidence) · [Results](https://github.com/ArielSmoliar/Winnilab/blob/main/docs/demos/m8-results.md)

![At 560 ms the key expires and a second refund posts. Reconcile fails at 31 possible arrival times.](docs/images/m8-evidence.png)

## Did the customer get refunded twice?

A retry returns a $48 receipt at 110 ms. The first request reaches the service at 370 ms and posts another $48. Compare three handlers, change how long the service remembers a key, then export the failing case and use it in CI.

[Try refund replay](https://winnilab.ariel-smoliar.chatgpt.site/demos/m7) · [Follow Tutorial 9](https://winnilab.ariel-smoliar.chatgpt.site/regression) · [Test your Python handler](https://github.com/ArielSmoliar/Winnilab/tree/main/labs/regression) · [Inspect 42 outcomes](https://github.com/ArielSmoliar/Winnilab/blob/main/docs/demos/m7-results.md)

![Refund comparison showing two refunds under the original policy and a single refund after reconciliation.](docs/images/m7-regression.png)

## Find the failure that happens after success

The agent saves a ferry receipt at **140 ms**. At **370 ms**, the original request finally reaches the ferry service. By then the service has forgotten the retry key. It reserves a second seat.

In Experiment Studio, select **Reconcile** and **Find failure**. Change the key lifetime from 150 to 250 ms and check the ledger again. The experiment covers three retry strategies across 128 identical conditions each.

[Download Experiment Studio](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m5.html) · [Try the experiment](https://winnilab.ariel-smoliar.chatgpt.site/sweep)

![Experiment Studio shows four failing timing combinations. The selected trace shows seat 2B reserved after the agent saved a receipt for 2A.](docs/images/studio.png)

## What if the user changes their mind?

Maya turns off auto-booking at noon. Her personal agent misses the alert and requests a $12 ferry ticket. Can the ferry service catch the mistake?

In Living Worlds, select **Mixed**, set the revocation alert to **Lost** and run the month. Change only the enterprise guard to **Verify** and run it again. On September 15, the agent makes the same request. This time the service blocks the charge.

[Download Living Worlds](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m6.html) · [Explore all 72 months](https://winnilab.ariel-smoliar.chatgpt.site/worlds) · [Try the paired exercise](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m6-study.html)

![Living Worlds compares three observation strategies. The September 15 inspector shows a booking request blocked by a current permission check.](docs/images/worlds.png)

## Compare and verify repairs

Run `winnilab interventions examples/interventions/return.json --trusted-source -o repairs.json` from an installed checkout. The [intervention guide](examples/interventions/README.md) covers the portable simulator, optional native acceleration and verification against a separately retained source.

## Reconcile another workflow

Compare a trusted plan with actual effects, grants and independent confirmations. The [library return example](examples/reconcile/README.md) shows how a fulfilled obligation can still fail its authority check. The Python API and `winnilab reconcile` command run offline.

## Run it locally

Download [Winnilab 0.1.0](https://github.com/ArielSmoliar/Winnilab/releases/tag/v0.1.0) for the core wheel and optional native acceleration. [Install and verify](docs/release-notes.md) or [try a simulated repair](examples/interventions/README.md).

Use Python 3.12 or 3.13 on macOS or Linux. From a fresh terminal, install the core debugger and open the hotel example.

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

Open the private loopback URL printed by the viewer. **`match: fail`** means the replay reproduced the double booking. In the installed viewer, choose **Rewind to day 4**, **Shared**, then **Fork & compare**.

<details>
<summary>Generate the corrected fork from the terminal</summary>

Stop the viewer with Ctrl+C. Keep the original file and write the corrected history to a new path.

```sh
winnilab fork booking.local.json --policy shared -o corrected.local.json
winnilab compare booking.local.json corrected.local.json
winnilab replay corrected.local.json
```

The first difference is `output.key` at event 6. The corrected run holds one room and returns receipt `HH-831`. [Verify a handoff on a second machine](docs/tutorials/05-offline.md).

</details>

## What we test

[Explore the 292-case matrix](https://winnilab.ariel-smoliar.chatgpt.site/demos/m6-matrix) · [Run the checks](https://github.com/ArielSmoliar/Winnilab/tree/main/labs/compatibility) · [Try the ADK lab](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m4.html)

| Coverage | Cases | What runs |
| --- | ---: | --- |
| Google ADK, OpenAI Agents SDK, LangGraph and MCP Python | 48 | Each SDK runs 12 reservation cases with scripted decisions and local services. |
| Muse-style personal agents | 216 | Two fictional users, 72 month configurations and three observation strategies. No Meta software runs. |
| Poppy Operations v3 | 28 | Selected approval, retry and receipt checks on synthetic API exchanges. This is partial protocol coverage. |

A passing test can reproduce an unsafe outcome. Choose **Findings only** to inspect the deliberate failures, including duplicate bookings and missing receipts.

## Help test Winnilab

Try [one of twenty-seven browser tutorials](https://winnilab.ariel-smoliar.chatgpt.site/#tutorials) and [tell us where you got stuck](https://github.com/ArielSmoliar/Winnilab/issues/new?template=field-test.yml). Product teams can propose a failure using fictional data. Developers can contribute a regression test, a service or a fix. See the [contribution guide](CONTRIBUTING.md) for setup and test commands.

## Project status

See the [core release notes](docs/release-notes.md) for platform checks and limitations. Independent human pilots remain open.

[Full tutorials](docs/tutorials/README.md) · [Read the run format](docs/run-format.md) · [Follow the roadmap](ROADMAP.md) · [Apache 2.0](LICENSE)

*Meet Winni, the Cavapoo behind our name and logo.*
