---
title: Winnilab - Event-based simulator to test agents
emoji: 📷
colorFrom: blue
colorTo: green
sdk: static
app_file: index.html
fullWidth: true
license: apache-2.0
short_description: Can you stop an AI agent from buying the same camera twice?
tags:
  - agents
  - evaluation
  - simulation
  - debugging
  - ai-agents
  - agent-evaluation
  - tool-calling
  - agent-benchmark
  - discrete-event-simulation
  - transformers.js
datasets:
  - arielsmoliar/winnilab-agent-benchmark
models:
  - HuggingFaceTB/SmolLM2-360M-Instruct
---

# Would you buy it again?

An agent orders one camera. Checkout times out. Order history looks empty. What would you have the agent do next?

Try **Buy again** and count the receipts. Then choose **Check the order again** or **Retry with duplicate protection**. Each choice starts at the same point in a saved simulation. Compare the number of checkout attempts with the number of purchases.

Select **Run in Python** to reproduce all three outcomes, or **Compare agents** to explore an experiment with 84 fictional orders. The results describe seven configurations on a single task. The [method and limitations](https://github.com/ArielSmoliar/Winnilab/blob/main/docs/benchmark.md) explain why they cannot establish a model ranking.

Explore the [Winnilab Agent Benchmark on Hugging Face](https://huggingface.co/datasets/arielsmoliar/winnilab-agent-benchmark) to compare scripted policies across 50 public cases. The separate `camera_study` table summarizes the 84 orders by configuration.

## Would you ship this change?

[Compare agent updates](https://arielsmoliar-winnilab.static.hf.space/compare.html) on 46 matched cases. Both fix duplicate purchases. One also blocks a required secure summary. Inspect the first different action, export the JSON report or [run your own callbacks offline](https://github.com/ArielSmoliar/Winnilab/tree/main/labs/benchmark/comparisons). Four additional cases require concurrent workers.

## Test your evaluator

[Try the v1.2 playground](https://arielsmoliar-winnilab.static.hf.space/evaluator.html). Test five rules across 48 scripted runs, compare a double refund with a serialized repair, and inspect what happens when a sender trusts a revoked permission. Export JSON or [check your own Python evaluator](https://github.com/ArielSmoliar/Winnilab/tree/main/labs/benchmark/evaluators).

## Replay a failure

[Camera checkout](https://arielsmoliar-winnilab.static.hf.space/replays/shopping.html) · [Room reservation](https://arielsmoliar-winnilab.static.hf.space/replays/reservations.html) · [Late bookings and expired keys](https://arielsmoliar-winnilab.static.hf.space/replays/timing.html)

Choose **Verify before retry** or **Reuse the receipt**, then **Fork & compare**. The first changes the agent’s decision. The second changes the service guarantee. Export the regression and [check it in CI](https://github.com/ArielSmoliar/Winnilab/blob/main/labs/benchmark/dataset/README.md#verify-a-replay-in-ci).

## How it runs

The camera replay runs in your browser with no API key, model download or real transaction. Close it to explore the rest of Winnilab. In the optional LLM lesson, **Load model** downloads about 400 MB on first use to run [SmolLM2](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct) in your browser via Transformers.js. You can also try the testing exercise with recorded replies. Saved lesson progress is specific to this site and browser.

[Winnilab source](https://github.com/ArielSmoliar/Winnilab) · [Playground](https://arielsmoliar.github.io/Winnilab/) · [Test a Python agent](https://arielsmoliar.github.io/Winnilab/connect.html#camera-agent)

GitHub Actions publishes the [site build](https://github.com/ArielSmoliar/Winnilab/tree/main/site) from Winnilab’s main branch. Winnilab is licensed under Apache 2.0. See the included DM Sans license for the font.
