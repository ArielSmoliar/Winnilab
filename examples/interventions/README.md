# Simulate and verify repairs

An unauthorized guest tries to return three different books. Repeating the first correct return looks good on the first input but returns the wrong book on the other two. The clerk can fix all three by changing the actor. This example uses synthetic, independently trusted plans.

From the repository root with Winnilab installed, choose an unused output filename.

```sh
winnilab interventions examples/interventions/return.json --trusted-source -o repairs.json
winnilab verify-interventions examples/interventions/return.json repairs.json --trusted-source --backend python
```

The first command verifies the complete report before publishing it and refuses to overwrite a file. The second command lets a recipient check it against the original source. Both return exit status 0 on verified evidence and 2 on invalid input, failed verification or a file error. A verified report can describe a failed intervention. Check the `repair` field before interpreting the outcome.

## Choosing an implementation

The core wheel needs no compiler. See [native installation](../../native/README.md) to enable the optional C++17 simulator and checker. Both commands accept `--backend auto` (default), `--backend python` or `--backend native`.

- Auto uses the native pair when installed and compatible, and otherwise selects Python. The CLI prints the selected backend. Set native explicitly when falling back would violate service requirements. A native production error is surfaced to the caller.
- The native checker compares all expected fields in a compact UTF-8 representation. Unsupported representations, inputs over 2,000,000 bytes or a mismatch trigger strict Python replay. This maintains semantic verification for whitespace and key ordering variations. Selecting native requires the extension but does not bypass strict replay. Monitor latency on your actual input mix.
- Select Python to bypass the optional extensions or verify with a separate implementation. To roll back an installation, remove `winnilab-native` and restart workers. The portable core remains installed.

## Python API

```python
import json
from pathlib import Path
from winnilab.interventions import (
    intervention_backend, verified_interventions, verify_interventions,
)

source = Path("examples/interventions/return.json").read_bytes()
print(intervention_backend())
wire = verified_interventions(source, trusted=True)
assert json.loads(wire)["repair"] == "actor"
verify_interventions(source, wire, trusted=True, backend="python")
```

For a separate receiver, keep a trusted, independent copy of the original JSON. The lower-level `explain_interventions(decoded_source, trusted=True)` accepts stable, ordinary Python records decoded from trusted JSON and returns **unverified** bytes. Call `verify_interventions(retained_source_bytes, report_bytes, trusted=True)` at the receiver before using those bytes. Verification returns None on success and raises `winnilab.bundle.ContractError` on invalid evidence. The combined API executes the producer and a separate verification algorithm sequentially in the same process. For process isolation, run the verification command separately.

## Model and limits

The source is an object with a case identifier, jobs and frames. [return.json](return.json) shows every required field.

- Each independent job has a unique key, actor, action, witness, role and grant. A grant is null or includes id, issuer, holder, actions, start and end. The permission window includes start and excludes end.
- Each frame is a list of rows in job order. Each row has an inclusive deadline `by` and two plans, `proposal` and `reference`. Both specify actor, action, at, copies, payload and witness. Copies must be 0, 1 or 2. Each copy emits a simulated receipt and witness statement on consecutive integer ticks. Use nonnegative integers up to 2^53 − 1, including the last tick.
- Text fields are nonblank strings up to 256 characters. Payloads are flat string maps with at most 64 entries. Grant action lists have at most 64 entries. Allow 1–64 jobs, 1–32 frames and at most 128 job-frame combinations. Source and report JSON files are each limited to 16 MiB. Duplicate keys and floating point numbers are invalid.
- The report lists first-frame differences, all observed results, suppression, the pinned first reference, and six single-field repairs across all frames. Fulfillment requires an on-time effect with the right action and payload. Actor, authority and witness checks are separate. A violation is decisive even if another fact is uncertain. Only a unique repair passing all frames is named. No such repair yields null. Ambiguous inputs raise an error.

Use this model only for independent obligations with known reference plans. The trusted flag is the caller's assurance of provenance. Verification establishes consistency with those inputs. It cannot authenticate an issuer, discover hidden external effects, establish real-world causality or approve an action. Use [reconciliation](../reconcile/README.md) for partial service evidence or batches of joined records. Existing booking, replay and fork commands keep their original behavior.
