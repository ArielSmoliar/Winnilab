# Optional native simulator and checker

Build this companion wheel on the deployment platform alongside the matching Winnilab version. The portable core works independently. This package never compiles code at import time. It requires CPython, C++17, Python development headers, and the simdjson headers and shared library. Use the project's supported Python 3.12 or 3.13 on Linux or macOS.

On Ubuntu 24.04 install `g++`, `python3-dev` and `libsimdjson-dev`. On macOS install the Command Line Tools and Homebrew simdjson. For Homebrew, set these before building.

```sh
export SIMDJSON_PREFIX="$(brew --prefix simdjson)"
export MACOSX_DEPLOYMENT_TARGET="$(sw_vers -productVersion | cut -d. -f1).0"
```

In an isolated Python environment, run from the repository root.

```sh
python -m pip install -r tools/build-requirements.txt
python tools/build_candidate.py --out dist
python tools/check_candidate.py dist
python -m build --no-isolation --outdir dist/native native
python -m pip install --no-index --no-deps dist/*.whl dist/native/*.whl
python -c "from winnilab.interventions import intervention_backend; print(intervention_backend('native'))"
winnilab interventions examples/interventions/return.json --trusted-source --backend native -o report.json
winnilab verify-interventions examples/interventions/return.json report.json --trusted-source --backend python
```

Set SIMDJSON_PREFIX to the installation prefix for other nonstandard include and library directories. The runtime loader must be able to find the matching simdjson shared library. The wheel is platform- and interpreter-specific. On macOS the wheel targets the running Python architecture even with a universal2 interpreter. Install a matching simdjson library. Keep the system library available and rebuild after ABI changes. Build from the same source revision as the core. Do not ship these local binaries as universal wheels.

Run the installed-package tests with `python -m pytest -o pythonpath= -q tests/test_interventions.py tests/test_series.py` after installing the project's test requirements. The [intervention guide](../examples/interventions/README.md) covers source constraints, independent verification, strict fallback and rollback.
