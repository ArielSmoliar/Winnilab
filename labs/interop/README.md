# Poppy Lab · Milestone 18

[Open the lab](https://arielsmoliar.github.io/Winnilab/demos/m18.html) · [Tutorial 22](../../docs/tutorials/22-interop.md) · [Eight exchanges](../../docs/demos/m18.json)

The lab pairs a scripted personal agent with a separate, local [Harbor House adapter](peer.py). It tests a fictional hotel booking. **Independent interoperability remains open.** Both programs are supplied by Winnilab. A pass applies only to the selected checks in the synthetic profile.

## Coverage

This lab targets the [Personal Agent Protocol 1.0 specification](https://personalagentprotocol.org/docs/1.0/spec) sections 3 and 7 and the [Operations extension v3](https://personalagentprotocol.org/docs/1.0/extensions/operations) sections 2–7. The runner uses a projection of those API exchanges. It keeps only the fictional fields used in the checks.

| Case ID | What the runner checks | Scripted peer | Final ledger |
|---|---|---|---|
| `changed` | Company returns r2 under the same operation ID. User approves $62 before a second send. | Pass | $62 |
| `stale` | Company performs r2 with only the $48 r1 approval. | Fail | $62 |
| `normal` | Discovery, version negotiation, approval challenge, user decision and final receipt agree. | Pass | $48 |
| `withdraw` | User withdraws locally between deciding and sending. Agent stops before dispatch. | Pass | Empty |
| `retry` | Retry after losing the first reply returns the same receipt and keeps one charge. | Pass | $48 |
| `duplicate` | A second charge follows the same approval. | Fail | $96 |
| `unsupported` | Company advertises Operations v2. Probe stops before sending a booking. | Inconclusive | Empty |
| `unauthorized` | Simulated access lacks the write scope. Service returns the scope challenge and records no charge. | Pass | Empty |

The two failures are intentional negative controls. Scope and user approval are distinct. The former uses a simulated grant. The latter binds a decision to an operation revision. Withdrawal is a personal agent policy enforced before sending, with no claim of a remote cancellation mechanism. The no-write result reflects the service evidence available at the last exchange.

Discovery checks a projected well-known document and Operations version. The test uses a single HTTP request format, explicit user approvals, two revisions, a fixed clock and one lost response. The test excludes HTTPS transport, redirect handling, account sign-in, token validation, JWT signatures, arbitrary structured fields, expiry boundaries, other extensions, and browser, conversation and MCP flows. It provides no certification.

## Run the probes

From the repository root, Python 3.12 or 3.13 is sufficient. No dependency installation is needed for the CLI.

```sh
python3 labs/interop/check.py matrix
python3 labs/interop/check.py run changed -o changed.local.json
python3 labs/interop/check.py verify changed.local.json
python3 labs/interop/check.py check changed.local.json
```

`matrix` runs the bundled peer in separate local processes, checks the expected verdicts, reconstructs every exported exchange and compares the result with the published JSON. Use `matrix --write` only to refresh reviewed evidence. `verify` reconstructs a supplied case from the projected responses, ledger and personal agent rules. This detects inconsistent edits without proving who supplied the evidence. `check` returns 0 for pass, 1 for a reproduced failure, 2 for invalid input and 3 for inconclusive. Output files are created exclusively.

## Connect a separately authored implementation

Supply a **trusted local Python adapter** explicitly. Python runs the adapter with your privileges. Use a dedicated offline environment and only fictional data. The file you verify cannot select or launch a peer.

```sh
python3 labs/interop/check.py run retry --peer /path/to/adapter.py -o trial.local.json
python3 labs/interop/check.py check trial.local.json
```

Each adapter invocation reads one JSON object on stdin with three fields.

| Field | Meaning |
|---|---|
| `scenario` | One of the eight case IDs above, used to configure the fixture and fault |
| `scopes` | An empty list for `unauthorized` or `["bookings:write"]` |
| `requests` | The full ordered request prefix starting with discovery, excluding local user decisions |

Start a fresh isolated fixture for each invocation, replay the prefix once and print a single JSON object to stdout with the last projected `response` and a separate `ledger` snapshot. Always read the peer's actual effects. Never infer a ledger entry from an HTTP success alone. Each invocation has a five-second deadline. Test only a resettable simulation, since reapplying prefixes to a persistent service could repeat actions.

Use the [JSON examples](../../docs/demos/m18.json) as the adapter contract. A request contains the HTTP method, target, and for bookings the headers and body. The approval header carries the operation ID, revision, user approver, fictional timestamp and input method. The probe retains the first reply for audit when the agent loses it. Each ledger row has a receipt alias, a revision and the amount in cents. Keep the fixed company, URL, operation, amounts and aliases. The allow-list in [check.py](check.py) rejects unrecognized fields and values before export. An adapter must map unsupported formats to an explicit error, never silently coerce them to a passing example.

Record the independently authored implementation, its version, coverage limitations and reviewed evidence outside the public checkout. Get permission before publishing anything. Until that comparison is available, the matrix documents local exercises only.
