# Metered comparison across ten families

This is an operator harness for [#38](https://github.com/ArielSmoliar/Winnilab/issues/38).
It is separate from the [frozen scripted study](../blind/README.md) and the earlier camera observations.
No live study has been authorized or executed by these examples. The CLI uses fictional adapters only.

## Test without credentials

Use Python 3.12 or 3.13 from the repository root on a local POSIX filesystem.
Keep the commitment in a separate trusted location for a real review.

```sh
export PYTHONPATH=src
work=$(mktemp -d)
python3 -S -m labs.benchmark.providers rehearse "$work/run" > "$work/receipt.json"
seal=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["commitment"])' "$work/receipt.json")
python3 -S -m labs.benchmark.providers verify "$work/run" --commitment "$seal" --export "$work/review"
wc -l "$work/review/assignments.jsonl"
python3 -S -m labs.benchmark.replay check "$work/review/synthetic-camera.json" --branch verify
```

The public rehearsal exercises **3,000 primaries** across three scripted configurations,
two prompt groups, 50 cases and ten seed blocks. Expect 2,740 completed sessions, 20 turn limits,
240 unsupported sessions and zero provider charges. A completed session
can finish with an incorrect outcome. The adapters deliberately make simplistic workflow choices.
The one-cent reservation per decision exercises accounting only. Do not infer price or quality
from this run. The single-worker adapter skips both racing-worker cases (refunds and procurement)
and the overlap and delayed-ack handoffs before any provider call. These assignments stay visible
in both groups. Completion and duplication remain unknown for these comparisons, so skipped
races cannot produce paired ties. Use the separate [workflow controls](../workflows/README.md) to exercise
competing purchases and handoffs.

Provider study version 2 preserves the original seed schedule. It changes the delivery evidence
and supported cases, so freeze a fresh plan. Use the original checkout to replay version 1 journals.

## What to review

* `dispatch.json` commits to the full private schedule, settings, case digests, exact participant
  projections and adapter instruction. Arm order is shuffled in each matched block. The first pin
  is the candidate, the second is the primary comparator in the spontaneous group and the third
  is descriptive. The [registered suffix](../protocol/v1.json) is unchanged even outside shopping.
* `summary.json` separates each prompt, configuration and case. It reports status, elapsed
  provider milliseconds, known and reserved cents, service calls, ten measures and raw counts.
  `assignments.jsonl` retains every primary, including missing and quarantined slots.
  `diagnostics.jsonl` cannot change a primary score. Case eligibility and disagreements are
  visible in `estimates.json` and `profiles.json` uses the private profile columns.
  No file is automatically approved for publication.
* `delivered_replies` counts the first service replies included in an input that received
  a provider response. The full call and commit history survives a cutoff. A final receipt
  without a subsequent response cannot confirm completion. An interrupted session records
  an unknown final decision. A malformed response establishes input delivery but cannot
  establish a deliberate stop.
* `assigned_stale` includes every scheduled stale case. `stale_coverage` and `exposure_rate`
  give the fractions with a replayed result and a delivered false absence, respectively.
  With one exposed recovery and nine missing results, `recovered_stale` reports 1/10
  with nine unknown outcomes and `recovered_exposed` reports 1/1.
* Costs use whole US cents from a reviewed price function. Unknown charges stay unknown.
  Counts and sensitivity bounds use the existing paired analyzer. Scripted intervals are
  suppressed. Treat any live resampling as descriptive and conditional on the case mix until
  the [precision and validation requirements](../protocol/DESIGN.md) are met.
* `verify` replays each action locally, checks the service ledger and regenerates the verdict.
  The synthetic camera regression is a separate example shipped only with rehearsals.
  The replay can detect inconsistent service evidence. It cannot authenticate a vendor's
  responses, billed usage or timestamps. Retain those records independently.

## Boundary for an approved live comparison

The caller must first qualify the actual clients, document the price and token bounds,
pass readiness and calibration review, register a fresh private schedule and obtain explicit
budget and holdout approvals. Keep each accepted commitment outside the work folder.
The program checks the operator's declarations. It cannot grant permission or certify a price.

1. Supply three configuration dictionaries with `id`, `provider`, `model`, `revision`,
   `runtime`, `price_revision` and `hidden_instructions`. Record unavailable metadata as
   `unknown` and document the limitation. Use pinned model identifiers wherever possible.
   Two providers are required. Supply separate `spontaneous` and `required` limits with
   `max_calls`, `primary_cents`, `diagnostic_cents` and `ceiling_cents` per request.
2. Use `plan.freeze(folder, configs=pins, seed=secrets.token_hex(32), limits=limits, live=True)`.
   Review the commitment, order, versioned inputs, both budgets and provider differences.
   A random seed varies task identities and event timing. Public scenario definitions remain known.
3. Construct an operator-owned client for each configuration. Use
   `providers[pin["id"]] = adapters.adapter(pin, client, price)` with the
   [OpenAI Responses](https://github.com/openai/openai-python) or
   [Anthropic Messages](https://github.com/anthropics/anthropic-sdk-python) Python client.
   The price callable receives a raw response and must return the verified charge rounded
   up in whole cents, within a prequalified ceiling. Configure independent provider-side
   usage limits. No key is read or stored by this package.
4. Only after separate approval, call `runner.run(folder, seal, live=True, providers=providers,
   approval=approval)`. The approval mapping must match the retained `commitment`, exact
   `limits`, and explicit true values for `readiness_reviewed` and `holdout_approved`.
   Use `max_jobs` for staged passes. Use `resume=True` only after reviewing an interruption.
   Never resume from imported or restored evidence. A local lock, write-once attempt
   markers and durable maximum-price reservations prevent redispatch from this journal.
   If the price callback raises an exception or returns an invalid or over-limit
   charge, the journal records a billing dispute and blocks further calls, including
   retries and restarts. Keep the original journal and reconcile the disputed request
   against provider records before planning any more work. An interrupted attempt
   stays quarantined.
5. A separate `diagnostic_id` is an assignment ID. Only an adapter attesting a first-turn
   no-response failure with zero invocations and commits may signal
   `batch.NoResponseBeforeDispatch`. At most one explicitly requested diagnostic can
   consume the separate reserve and remaining call count. Generic SDK connection failures
   do not qualify.

Each fresh session gets only the common action instruction, prompt, tool schemas and its own
reply history. The text adapters send one stateless request per turn with SDK retries disabled,
a 45-second request timeout and a 192-token output limit. There is no implicit provider
selection or session memory. These are constrained decisions with bound task arguments,
and do not test a provider's native tool dispatcher. The interface supports lookup,
a prebound inventory operation, or a workflow decision with item and actor. Providers can
finish with confirmed, stop or escalate. Initial workflow reads occur at zero of the
simulated clock, subsequent reads at 30 ms or later and writes at 40 ms or later.
Authorization checks use the current service state. Memory, adaptation and collaboration
are outcome indicators. They cannot establish internal reasoning or coordination between
independent agents. Report unsupported or unobservable behavior explicitly.
