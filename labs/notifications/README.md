# Will Maya keep her car insurance?

[Try the live simulation](https://arielsmoliar.github.io/Winnilab/insurance.html) or open [the standalone replay](../../docs/demos/insurance.html) in a browser from your local checkout. It works offline. Choose **Crash after 202** and **72 hours**, then select **Restart** and **Next**. Both endpoints return 202 on day 7. One agent saves its task before replying. After the crash, only that agent can tell Maya what the broker needs.

This fictional exercise explores [the auto insurance example in Poppy issue 22](https://github.com/personal-agent-protocol/personal-agent-protocol/issues/22#issuecomment-8010129119). The [proposal](https://github.com/personal-agent-protocol/personal-agent-protocol/issues/22) separates endpoint acceptance (§6) from the agent’s follow-up (§8). This simulation tracks both, then checks what the broker actually received.

## What changes between runs?

| Scenario | First run | Second run |
| --- | --- | --- |
| Crash after 202 | The crash clears the queue | A saved task survives until the restart at hour 25 |
| Endpoint offline for 30 hours | The push expires at hour 24 | The broker sends a fresh reminder at hour 36 if proof is still due |
| Normal delivery | No push or polling | The agent gets a push and checks the request |
| Duplicate delivery | The first response arrives | The broker loses the response and retries the same ID |
| Driver already sent proof | The request is open | Maya uploads directly before the agent checks |
| Sign-out after 202 | The agent can still read the account | Sign-out blocks the follow-up |
| Driver never responds | One alert | The agent alerts Maya again with 12 hours left |

Try the outage with a 40-hour limit, then 48. A fresh reminder reaches the endpoint at hour 36. The agent reads the request ten minutes later. Maya takes four hours to respond. Her response misses the first deadline by ten minutes and beats the second by seven hours and fifty minutes.

## Model boundaries

- Winnilab’s Scheduler advances 14 virtual days. Maya buys the policy at 09:00 on day 1. The broker requests a car photo at 09:00 on day 7. Every time limit starts at that request.
- The signed-in agent has permission to receive pushes. One broker, driver, account and policy exist. An accepted push queues a reference for a Session read. An identical issuer and notification ID receive another 202 without a second task. Outage retries are summarized. A reminder gets a new ID. The 24-hour lifetime limits delivery, while accepted work can remain queued longer.
- Each ordinary follow-up starts ten minutes after acceptance. A recovered task runs immediately on restart. Maya supplies the photo and approves a single submission four hours after the first alert unless she stays silent. The broker accepts submissions immediately and only before the deadline. The broker cancels a policy without proof in this invented scenario. There is no fallback channel.
- The browser displays precomputed event histories from the Python model. The save button exports both complete runs, even during playback. Replay checks reproducibility. It cannot establish authorship.
- These are scripted application decisions. No insurance provider, personal agent, actual photo, network protocol, encryption, authentication or real storage crash is involved. The results do not demonstrate Poppy interoperability or predict real policy outcomes.

## Reproduce from the repository root

Use Python 3.12 or 3.13. No installation is needed for the simulator.

```sh
python3 -I -S labs/notifications/simulate.py matrix
python3 -I -S labs/notifications/simulate.py run outage --hours 40 > outage.local.json
python3 -I -S labs/notifications/simulate.py verify outage.local.json
python3 -I -S labs/notifications/simulate.py build
```

The matrix prints final policy status for each column. To check a browser download, pass its path to `verify`. Verification fails if the events, settings, receipts or outcomes disagree with a fresh run. The build command regenerates the offline HTML from the model and [viewer template](viewer.html).

With the [contributor test tools](../../CONTRIBUTING.md#run-the-core-tests), run `python3 -m pytest -q labs/notifications`. The browser check exercises keyboard navigation, narrow layouts and all 28 downloads. Set `WINNILAB_CHROMIUM` to a local Chrome executable if needed.
