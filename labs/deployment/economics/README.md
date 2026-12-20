# What does a durable support resolution cost?

Try the fictional Harbor support desk from the repository root on Python 3.12 or 3.13. No provider calls, customer records or installation are needed.

```sh
export PYTHONPATH=src
python3 -S -m labs.deployment.economics
python3 -S -m labs.deployment.economics --json > /tmp/harbor-costs.json
python3 -m pytest -q labs/deployment/tests/test_economics.py
```

## Start with service quality

Each operating mode receives the same 100 requests and service targets in the [support plan](../examples/support.json). We run the [existing simulator](../SIMULATION.md) with unchanged policies and seed. Within each load we sweep 1–6 generalists, 1–4 specialists and two weekday shifts, 08:00–14:00 or 08:00–18:00 UTC. The 48 rosters for each mode and load are alternatives for the same cohort.

The first table in each report shows the roster with fewest paid hours covering the **initial queue**. This requires no abandoned or pending primary requests and no queue length or maximum wait breaches by ticket type. Ties favor fewer generalists, then fewer specialists. A feasible plan also has to meet every pilot decision limit and serve follow-up contacts. We list late replies separately from wait limits because the first reply may come after handling.

| Rush example | Generalists | Specialists | Paid hours | Mean handling | Cost per durable resolution |
| --- | ---: | ---: | ---: | ---: | ---: |
| People only | 5 | 3 | 720 | 17.82 min | $346.43 |
| AI drafts | 4 | 3 | 630 | 15.00 min | $318.05 |
| AI first | 3 | 3 | 540 | 12.70 min | $281.53 |

All three teams need at least three specialists for initial rush coverage even as mean handling time falls. The mean includes completed initial jobs, including automatic service, and excludes waiting and repeat work. Staff minutes include repeat work. See `skills` for busy minutes, paid hours, utilization and peak waiting per skill.

**No tested roster is feasible.** Every selected team resolves 89 of 100 requests durably. Only 35 of 40 status requests pass against a target of 36, and two repeat contacts go unserved. Lower modeled cost cannot justify staffing changes or deployment.

## Reconcile the bill

The [illustrative price file](prices.json) uses integer USD cents and records the price date and revision. Pass a local copy with `--prices PATH`. Set unavailable prices to null. A missing rate for a used resource suppresses totals and unit costs while preserving known charges and missing line names. Zero use costs zero. The JSON report `winnilab-support-economics/1` follows [the efficiency convention](../../benchmark/efficiency/README.md) of USD microdollars. Unit costs divide unrounded total microdollars by all assigned requests or by durable resolutions. Zero resolutions give a null unit cost.

- We charge the whole 19-day horizon beginning January 4, 2027. Five intake days and fourteen additional days allow completion and observation of repeat contacts. The desk pays for 15 weekday shifts, including idle follow-up capacity. A dedicated roster over this full horizon is a conservative assumption for a single cohort.
- Each minute is assigned once to service, approval review, correction, supervision, escalation, repeat work or unused paid time. Supervisor time replaces the corresponding desk rate. Specialists use their own hourly rate. Each line rounds once to the nearest microdollar.
- QA is a separate external review fee for every assigned case. Tool charges count policy reads, order lookups, proposals, handoffs and service commits. An existing merchant credit predates the support assignment and carries no new service charge.
- Each assisted or AI-first arrival assumes one model call even when escalated. The simulation makes no paid calls. Setup and operating overhead are incremental AI charges paid once per horizon. Core desk overhead shared by all modes is excluded.

In the worked control, 500 generalist minutes at $60 per hour include 400 busy minutes and 100 idle. With other costs zero, $500 over 100 assignments and 80 durable fixes gives **$5 per case and $6.25 per durable resolution**.

## What changes the comparison?

After selecting each mode’s roster, the comparison freezes it. Eight paired reruns change one assumption at a time. All arms share each demand history. Existing cases keep their original IDs and random draws.

- Volume changes from 100 to 80 or 120, removing or adding four arrivals per day at a fixed overall mix. The rush model still spaces arrivals two minutes apart.
- Confidence cutoffs of 60 and 95 move AI-first escalations from 41 to 90 out of 100, compared with 67 at the default 80. No additional model errors are simulated.
- Sampled service, specialist, review and rework durations scale to 80% or 120%, rounded to whole minutes.
- A known model price varies from zero to twice the listed rate. Unpriced model calls stay unknown.

For each workload, `sensitivity.variants` reports paired differences against human service. `scenario_ranges` spans observed outcomes across these assumptions, including coverage failures. This range is descriptive. It provides no statistical confidence level. During a rush, higher volume, escalation or handling time breaks the AI-first roster’s queue coverage.

The break-even ceiling solves `(fixed cost + calls × price) / AI durable ≤ human cost / human durable` for the largest whole microdollar per call. All other prices, outcomes and rosters stay fixed. At ordinary load AI first costs more even with free model calls. Under rush assumptions the modeled parity ceiling is $57.7933 per call. Such a large difference reflects paid idle capacity. It does not establish a safe expansion.

The bundled [calibration check](../calibration/README.md) flags synthetic, failed and missing segments. Optionally pass `--calibration PATH` with a local aggregate check report to inspect coverage gaps. The sweep always uses the fictional intake week and fixed weekday shifts. A passing historical check alone cannot turn it into a staffing forecast.
