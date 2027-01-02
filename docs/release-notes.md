# Winnilab 0.1.0

This document records the published 0.1.0 release, not later candidate validation. The unpublished 0.1.1 packaging plan and separate approval gates are described in [PyPI publishing readiness](pypi-publishing.md).

[Winnilab 0.1.0](https://github.com/ArielSmoliar/Winnilab/releases/tag/v0.1.0) contains the portable wheel, core and optional native source archives, recorded samples and platform results. The maintainer approved the stable tag with independent human pilots still open. This distribution uses GitHub Releases.

## Install and verify

Follow the [release instructions](https://github.com/ArielSmoliar/Winnilab/releases/tag/v0.1.0) to check the files and install the wheel in a fresh environment. For native acceleration, build the matching source archive on the target host with C++17 and simdjson. See the [platform requirements](../native/README.md) and [repair example](../examples/interventions/README.md). Use the Python backend for independent verification or rollback.

[Release CI](https://github.com/ArielSmoliar/Winnilab/actions/runs/50718648588) tested the same wheel on Linux x86-64 and macOS arm64 with CPython 3.12 and 3.13. Each job passed 210 core tests and 45 focused tests with native acceleration installed. The attached test-results.zip contains the results and limits. [Issue 11](https://github.com/ArielSmoliar/Winnilab/issues/11) tracks release verification.

## What the demo establishes

[Install and share a case](tutorials/05-offline.md) or [open the downloadable preview](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m3.html). The package includes a real recorded planning decision, virtual clock, two scripted workers, simulated hotel, local viewer, one checkpoint, comparison and child export. The downloadable HTML embeds precomputed branches. Its file checker compares bytes locally. Only the Python engine executes a new fork or replay.

The [fixture](../examples/booking/recordings-real.json) was generated offline with MLX on a fictional prompt. It contains the normalized chat request, model settings and structured response. An independent reviewing agent inspected the content for sensitive information and repeated the capture from cached weights, matching every byte. The model chose `watch` with `confirm_key` false. A first prompt produced a second confirmation request, and another produced a string instead of a boolean. The final prompt specified the supported boolean explicitly. The capture removes Markdown fences and parses JSON without changing values. This is a playback test. It offers no evidence about model quality.

* Model — mlx-community/Qwen2.5-0.5B-Instruct-4bit at `a5339a4131f135d0fdc6a5c8b5bbed2753bbe0f3`, greedy decoding, 64-token cap.
* Capture environment — Python 3.14.5, mlx 0.31.2, mlx-lm 0.31.3, transformers 5.12.1. [Capture script](../tools/capture_planner.py) accepts a local snapshot directory. These packages are optional and excluded from runtime and CI.
* Fixture SHA-256 — `c9fa1ce084b652fa64dff86b07ac379d4f83e725c6f13e3f6b7af401a0569edd`. The replay adapter separately pins the canonical record digest. Missing or altered calls stop instead of contacting a provider.

## Build and audit

From a clean checkout, use Python 3.13 and an empty virtual environment. Fetch the build tools once. No runtime dependencies need downloading.

```sh
python3 -m venv .builder
. .builder/bin/activate
python -m pip install -r tools/build-requirements.txt
python tools/build_candidate.py --out dist
python tools/check_candidate.py dist
PYTHONPATH=src python tools/verify_m3.py
PYTHONPATH=src python tools/benchmark_limits.py > limits.json
```

The build creates the wheel, source archive, portable parent and `SHA256SUMS`. The CI build also adds an exported child, offline HTML, this document, Tutorial 5 and `EXTRAS.sha256`. For a source rebuild, use `docs/demos/handoff.json` as the reference child and skip the extra-manifest check. Compare hashes from the same build. The workflow checks a second build in the same environment for reproducibility.

[Candidate CI](https://github.com/ArielSmoliar/Winnilab/actions/workflows/ci.yml) transfers a single build to CPython 3.12 and 3.13 on macOS arm64 and Linux x86-64. The acceptance jobs check the wheel outside the checkout, exercise the browser and CLI, rerun every demo and produce per-platform `limits.json` and test reports. Each fresh benchmark process measures execution, memory, viewer setup and page fetch separately. One observation per case is a smoke measurement, not a latency guarantee.

## Limits and pilot status

* Maximum 10,000 events and 16 MiB per file. Full validation and serialization can require far more memory than the input. Keep this in mind when sharing traces.
* Only one booking checkpoint, two key policies and the supplied recording profiles are supported. Recorded runs need at least four days of rates. The viewer binds to loopback. Checksums do not authenticate the sender.
* The [diagnosis pilot](demos/README.md#diagnosis-pilot-still-open) has no human timing results. The [child handoff](https://github.com/ArielSmoliar/Winnilab/issues/8) and [reuse exercise](https://github.com/ArielSmoliar/Winnilab/issues/10) still need independent human participants. No human time, success rate or missed target has been inferred from automation.
* In a separate AI exercise an agent reused the unmodified scheduler for a [ferry seat allocator](../examples/ferry/README.md). Its first attempt lacked capacity feedback. The second had real seat inventory and 12 checked cases. The agent had prior code familiarity. Its exercise does not establish the two-hour human onboarding target. The standalone ferry service has no browser or checkpoint integration.

The original CI notes and Tutorial 5 in the release assets describe the build before publication. Use the [current walkthrough](tutorials/05-offline.md) for public downloads.
