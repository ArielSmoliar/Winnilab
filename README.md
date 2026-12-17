# Winnilab

**Reproduce agent failures, trace them across simulated time, and test a fix.**

Winnilab is an open-source project for a discrete-event simulation engine and visual debugger. It is for engineers who need to understand what an agent tried to do, what it remembered after a restart, and what an external system actually did.

> **Project status · Design stage.** The first release is planned in three stages. You can investigate a synthetic incident below. The screenshot shows a design prototype. There is no installable engine or SDK yet.

[Tutorials](docs/tutorials/README.md) · [Roadmap](ROADMAP.md) · [GitHub milestones](https://github.com/ArielSmoliar/Winnilab/milestones) · [v0.1 engineering plan](docs/engineering-plan.md) · [Acceptance tests](docs/test-plan.md)

## Investigate a double booking

Maya asks for one room if the price falls to $220 or less. Three weeks later she has one confirmation. The hotel has two reservations for $198 each.

[Try the 32-event log on your own](examples/booking/incident.txt) or follow the tutorials before opening the diagnosis.

1. [Investigate a double booking](docs/tutorials/01-investigate.md) · Trace the handoff and worker crash in five minutes. No code required.
2. [Test a retry policy](docs/tutorials/02-retry-policy.md) · Run six cases in standalone Python and see how a passing test can miss a duplicate room.

<details>
<summary>See the diagnosis and the experiment we want Winnilab to run</summary>

On day 4 the planner transfers the price watch without the original booking key. On day 21 the hotel accepts a reservation. The primary worker crashes before saving the receipt. Its replacement retries with a different key, so the hotel treats the retry as a new request.

Restore the state just before the handoff. Preserve the key, keep the prices and crash fixed, then compare both runs. In this example the hotel returns the first receipt when it sees the same key again.

| Expected result | Original | Preserve the key |
| --- | ---: | ---: |
| Reservation attempts | 2 | 2 |
| Rooms held | 2 | 1 |
| Receipts saved by the agent | 1 | 1 |

Counting receipts alone misses the failure. The test needs to inspect hotel records too.

![Visual debugger concept showing the timeline and hotel records for the synthetic incident](docs/images/incident-replay.png)

</details>

## First release

- **Simulate** a workload locally with a virtual clock, scripted agents and a stateful service.
- **Replay** a recorded run offline. Stop when a required recording is missing or no longer matches.
- **Inspect** the event sequence, saved state and external effects in the browser.
- **Fork** from a checkpoint, change one policy and compare the resulting state with the original.

The same event history will power automated tests and visual investigation. The project is independent of OMNeT++ and specific agent frameworks.

## Get involved

Start with the [shared run format](https://github.com/ArielSmoliar/Winnilab/issues/1). Once the sample is ready, the engine and viewer can proceed in parallel. See [work assignments and handoffs](docs/delivery.md#parallel-development) or [plans for the public demo](docs/delivery.md#public-site).

[Open an issue](https://github.com/ArielSmoliar/Winnilab/issues/new) with a minimal, synthetic failure case. Include the intended outcome, the ordering of events and which system can confirm what happened. Omit real customer data, credentials and production traces.

## License

[Apache License 2.0](LICENSE).
