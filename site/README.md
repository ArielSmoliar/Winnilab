# Winnilab playground and tutorials

[GitHub Pages](https://arielsmoliar.github.io/Winnilab/) and [Sites](https://winnilab.ariel-smoliar.chatgpt.site/) are public. GitHub Pages serves the web build of this repository. Sites has a separate deployment. Publishing one does not update the other.

The homepage offers a [camera checkout](https://arielsmoliar.github.io/Winnilab/#checkout), [hotel booking](https://arielsmoliar.github.io/Winnilab/hotel.html), [budget email](https://arielsmoliar.github.io/Winnilab/play.html#mail), and [searchable tutorial directory](https://arielsmoliar.github.io/Winnilab/#tutorials). The [tester brief](https://arielsmoliar.github.io/Winnilab/test.html) opens a separate guided study.

## Build the website

Use Python 3.12 or 3.13 from the repository root. The builder reads all twenty-seven lessons, demos and fictional records from the current checkout. A shallow clone or extracted source archive works offline with the Python standard library. The labs are optional.

```sh
python3 site/build.py
python3 -m http.server --directory dist/site --bind 127.0.0.1 8080
```

Visit [the preview](http://127.0.0.1:8080/), or open `dist/site/index.html` directly. Edit the homepage, shared navigation, styles, and browser interactions in [playground/](playground/). The builder generates the directory from the same [lessons](lessons.py) as the tutorial pages. Both hotel entry points use the same six cases. When refreshing lab examples, regenerate the corresponding demo in `docs/demos` and verify each lesson against its saved run. The hotel comparison reads room counts and receipts from the release and handoff fixtures. The retry exercise reads all six cases from the comparison report.

### Compare my agents

Build the website and open `dist/site/compare-agents.html`. The [guide](playground/compare-agents.js) and [model](playground/compare-agents-model.js) compare two decision functions. Every case starts with a fresh simulated service. A lost reply hides a completed write and a stale first lookup. A lost request leaves no write. The denied case blocks sends. A normal case responds immediately. After eight decisions the trial stops. A completed request needs exactly one write and a visible confirmation before the agent finishes. A refusal must stop without sending. Review requests remain unresolved.

Use the 12 practice cases, three normal cases or a UTF-8 CSV of 1–60 rows with the header `task,condition`. Tasks are `refund`, `booking` or `message`. Conditions are `normal`, `lost_reply`, `lost_request` or `denied`. Map only authorized, de-identified categories. Repeated rows add weight. No raw traces, identifiers or historical outcomes are needed.

Step 4 embeds the selected list into a [Python runner](playground/compare_agents.py). Run `python3 compare_agents.py` for examples or `python3 compare_agents.py --custom --out mine.json` with two trusted local modules named `agent_a.py` and `agent_b.py`. Each exports a synchronous or async `decide(view)` accepting task, allowed, status and history. Return send, check, finish, stop or review, either directly or as an action field. The runner launches a new interpreter per case and side, with a 15-second limit. Processes can still access files and the network. Use trusted offline test copies with credentials and live actions removed.

The browser checks the case sequence and recomputes effects from the action lists. It cannot authenticate a report. Missing runs retain their assignment, have unknown cost and block a recommendation for the affected task. Durations and costs are estimates. The same cases drive route selection and scoring. Verify the mix on new cases before any pilot. Run [the comparison checks](check_compare_agents.py) as part of `python site/check.py`.

### Test the winning setup on new cases

Open `dist/site/test-winner.html` or choose **Continue with this mix** in the last comparison step. **Save setup for later** exports `winning-setup.json` with the original case labels, assignments, estimates and any local runner report. The [guide](playground/test-winner.js) checks those inputs and recomputes the earlier score. The file contains no agent code. Keep the same agents across rounds. The browser cannot authenticate imported actions.

Lock the assignments before revealing either set. Only the assigned side counts for each task. The first test includes two missed lookups after a successful write and a separate case with two dropped sends. The final test uses three missed lookups or a dropped send followed by a successful write with a lost reply. Each final case runs twice, with and without service-side protection. Protection assumes the service stores one result per request ID and returns the receipt on a repeat send. Different requests get separate records.

For Python, use the round-specific runner in a new folder each time. Use the same command and trusted offline agent modules as in the comparison. Open that round’s `pair.json` in the guide. A missing assigned result blocks a passing verdict. Costs exclude duplicate payments and the cost of implementing protection. These fixed fictional cases are new relative to the comparison. Once seen, they are regression examples, not independent evidence for a live rollout. The [browser checks](check_winner.py) exercise both paths.

The final build step in `site/hosted.py` applies shared colors, keyboard focus, mobile target sizes and accessible markup to the website copies of the labs. It runs after packaging the offline starter. Each standalone page keeps its own styles and scripts. When updating a lab template, check the corresponding markup in the build step and run the browser checks below.

## Publish to Hugging Face Spaces

[Publish Winnilab to Hugging Face](../.github/workflows/huggingface.yml) runs on pushes to `main` and manual runs on that branch. It builds from source and mirrors only `dist/space` to the public static Space. Edit the [Space card](space/README.md) and site sources here. The next sync replaces manual edits on the Hub and removes retired files.

After building the website in a clean checkout, run `python site/space/build.py` once and open `dist/space/index.html`. The Space opens the camera replay on arrival. Confirm all three receipt outcomes, close it and check that `index.html#python` opens directly. The regular Pages output in `dist/site` stays separate.

The GitHub repository variable `HF_SPACE_ID` selects the destination (`owner/space-name`). To set up a new destination, create a Static HTML Space, then [trust GitHub Actions](https://huggingface.co/docs/hub/trusted-publishers) for this repository, branch `main` and workflow `huggingface.yml` in its settings. Set the variable and dispatch the workflow from `main`. No stored Hugging Face token is needed. Unset the variable to pause deployment.

## Optimize my agent architecture

Open [the guided search](https://arielsmoliar.github.io/Winnilab/optimize.html) or `dist/site/optimize.html`. No account, API key or model download is required. The [lesson](playground/optimize.js) starts with practice numbers. A text brief includes the decision, inputs, stress tests and pilot checklist. Step 1 validates a saved JSON plan and recomputes the search from inputs and preferences. Refreshing clears the tab.

The [simulation](playground/optimize-model.js) groups completions by minute for up to 10 million starting requests, 10,000 agents and 100,000 reviewers. All requests arrive at opening. One agent handles one request at a time. Model calls must finish within seven hours. Handoffs use rounded cumulative counts and assume every failure is detected. Quick and Expert can work alone or in sequence with a separate failure rate on forwarded requests. The [review queue](playground/economics-model.js) works until hour eight. Unfinished work counts against the deadline. Daily cost includes both models’ completed calls, full-day hosting and eight hours per reviewer. Tool fees, retries and repeat requests are excluded.

The search samples team sizes across the permitted range and near estimated capacity. Two-stage teams assign approximately 10%, 25% or 50% of agents to Expert. The guide ranks matching plans by normal-day cost, time to reach the goal or number resolved by the deadline. A stricter search requires the same team to pass on all four days. The variations add 25% demand, five percentage points to each model handoff rate, or both. These scenarios have no probability weights. The best sampled plan can miss a better untested combination. Check measured rates and undetected errors in a supervised pilot.

Run `python site/check.py` after building. The [architecture checks](check_optimize.py) cover handoff timing, late reviews, charges, team limits, infeasible targets, ranking, stress search, saved files and small screens.

## Connect any agent

Open [the eight-step guide](https://arielsmoliar.github.io/Winnilab/connect-any.html) or `dist/site/connect-any.html`. The [builder](connect_any.py) bundles [the kit](connect_kit/README.md) as `winnilab-connect.zip` and runs its Python starter twice for each task. The expected failure is a duplicate after a lost reply. The repair looks twice when the first check is empty. The normal reply, lost request and denied request provide controls. All three tasks use the same simulated service semantics.

The [browser lesson](playground/connect-any.js) replays only bounded action sequences. Practice mode uses the packaged starter’s saved runs and a one-check experiment. Local mode requires matching task, connector and starter or custom reports. The browser rejects extra fields and invalid or incomplete sequences and recomputes service effects and pass/fail outcomes. It cannot authenticate the originating agent. A comparison download is for review and is separate from the individual input reports.

Start a fresh Python 3.12 or 3.13 environment for each optional SDK. The [connector recipes](connect_kit/README.md#connector-recipes) list the tested versions and required entry points. The SDK starters use scripted models, the REST starter uses loopback and the MCP starter uses a local process. User code can still access real resources, so only run trusted test copies with live tools and external calls removed.

Run `python site/check.py` for [browser and kit tests](check_connect_any.py), including a custom async function, loopback HTTP, file validation, Windows command rendering, all task choices, duplicate detection and recovery. To smoke-test an optional SDK, install the corresponding package in an isolated environment, extract the kit and run both commands below. Replace langgraph with the chosen connector. Expect exit codes 1 and 0, respectively.

```sh
python connect_agent.py langgraph refund --out before.json
python connect_agent.py langgraph refund --repair --out after.json
```

## Simulate my production environment

Open [the eight-step lab](https://arielsmoliar.github.io/Winnilab/production.html) or the local build at `dist/site/production.html`. Start with Winni’s practice records. In step 2, choose the slower second shift to see the mismatch warning, or select **Use my own CSV** to download a working template. The [lesson](playground/production.js) processes files in memory. Refreshing or resetting clears the session. Check the description and aggregate results before sharing the downloaded text brief.

Use one queue, a constant team and two distinct, comparable eight-hour shifts with no initial backlog. Include every arrival, including work completed after close. Only use authorized, sanitized histories with a known wait and a single uninterrupted work interval per request. Omit names, payloads and identifiers. Prepare a UTF-8 CSV up to 1 MB with the exact heading below, 20–5,000 rows per shift and five unquoted integers per row.

```csv
shift,minute,work,wait,people
1,15,8,3,4
```

This illustrative row describes a request arriving 15 minutes after opening on the first shift. After a three-minute wait, one of four people spends eight minutes on it. Use shift 1 for the earlier day and 2 for the later day. Arrival minutes range from 0 to 479, work from 1 to 480, wait from 0 to 1,440 and people from 1 to 1,000. The importer checks concurrency and rejects identical shifts. Only the operator can confirm the shifts are complete and independent.

The [event model](playground/production-model.js) replays known later arrivals using earlier service durations in arrival order, cycling if needed. People take the oldest ready work first. The later shift’s observed waits and durations are reserved for comparison. The exercise allows 10% variation from replayed mean work, five minutes in the nearest-rank 95th percentile of total elapsed time, and five percentage points in on-time completion. A miss marks subsequent experiments as practice. These teaching thresholds and a single comparison cannot establish forecast accuracy.

The AI experiment routes requests by rounding cumulative shares. Each agent processes one task at a time for a fixed duration. A handoff joins the human queue when the agent finishes and needs the original work duration. Other AI attempts are assumed correct. A rush adds requests at existing arrival times. Staffing cost includes the full shift and active overtime at the same hourly rate. AI cost includes a full shift for every configured agent if any attempt occurs, plus per-attempt fees. The four cases illustrate sensitivity to assumptions. The model excludes breaks, priorities, abandonment, errors, follow-up and setup costs.

For multi-day evidence with remedy checks, use the separate [calibration lab](../labs/deployment/calibration/README.md) and [private support replay](../labs/deployment/shadow/private/README.md). The simplified CSV is specific to this browser lesson. [Browser checks](check_production.py) run as part of `python site/check.py`.

## Enterprise Agent Economics

Open [the guided planner](https://arielsmoliar.github.io/Winnilab/economics.html) or build the site and open `dist/site/economics.html`. The [shift model](playground/economics-model.js) uses fictional scenarios. The support preset borrows the per-call price and supervisor wage from [Harbor’s example price sheet](../labs/deployment/economics/prices.json) and the middle [review duration](../labs/deployment/examples/operations.json). Other inputs are illustrative. Use the [support report](https://arielsmoliar.github.io/Winnilab/support-report.html) for the detailed case mix and follow-up outcomes.

Each comparison uses one initial queue, identical agents and a fixed number of people. Every agent finishes one task per service interval for seven hours. We round the cumulative number of escalations to the nearest whole task at each completion. People can start a review as soon as a task arrives or a previous review ends. Reviews ending exactly at hour eight count. For each arrival time, divide the remaining handoffs by the number of whole review slots per person until close, rounding up. The maximum across those times gives the minimum roster for clearing this queue. Unserved work is visible and carries no additional cost or credit.

The daily bill adds all hosted agents, eight hours for each reviewer and the model calls on every attempted task. The model rounds the aggregate call charge to cents. Success counts unassisted completions plus reviews that fix a task. Cost per success is unavailable if no task succeeds. Among the compared plans meeting the service goal, we choose the lowest unrounded cost per success, breaking ties by daily spend then agent count. The one-time setup cost is separate. Payback divides that expense by positive daily savings against the current unit cost for the same number of successes and rounds up to a full workday. Validate which costs are actually avoidable.

Stress cases vary demand and escalation rates individually and together. The resulting range describes only those scenarios. The model assumes constant handling times and excludes retries, carryover and longer-term quality effects. Check it against historical operations before interpreting any estimates as predictive.

The JSON plan stores the example ID and numeric inputs. Reopening recalculates the comparison and ignores supplied outputs. The text brief summarizes the selected plan, alternatives and stress cases. The [offline checks](check_economics.py) cover both downloads, a hand-calculated day, queue boundaries, minimum staffing, missing successes and payback.

## Build your first agent

The [seven-step guide](https://arielsmoliar.github.io/Winnilab/build.html) runs locally in the browser. The [lesson](playground/guide.js) simulates a fictional store and keeps its receipts separate from what the shopper sees. Only the learner’s choices and progress are saved to local storage on that website. The optional planning worksheet stays in the open page unless downloaded.

The builder embeds [shopper.py](playground/shopper.py) in the lesson. After all tests pass, the learner can export it with their chosen name and budget. Keep its rules in sync with the browser simulation. [The guide checks](check_guide.py) exercise mistakes, recovery, persistence, reset, and both downloads. They compare the downloaded program with the repository template before running it in isolated Python.

## Connect your agent to an LLM

[Lesson two](https://arielsmoliar.github.io/Winnilab/llm.html) uses the same [shopper](playground/shopper.js) with its verified receipt policy. It reads a completed first lesson from this origin or accepts the original export after matching its entire template. Learner files are never executed. Requests and replies stay in memory.

Only the Load model button starts the [worker](playground/model-worker.js). It loads Transformers.js 3.8.1 from jsDelivr and the quantized SmolLM2-360M-Instruct weights from a pinned Hugging Face revision. Allow about 400 MB on first use. Serve over HTTP for local testing. The [browser tests](check_llm.py) replace the worker to exercise cancellation, retries, unexpected replies, shopper rules and exports offline. After changing the model or prompt, also use a real browser to check both example requests. Review the exact reply before approving. With Scout, a $90 Pocket should pass and a $170 Zoom should be skipped.

The optional [Python extension](playground/llm_extension.py) is appended to the exported shopper in the browser. It sends a single approved request to the OpenAI Responses API using a key entered at a hidden terminal prompt. It may incur API charges. Keep real credentials out of the site and automated tests.

## Test your agent in Winnilab

[The testing guide](https://arielsmoliar.github.io/Winnilab/llm.html#test) shares the LLM lesson’s tab. The final link keeps the shopper, request, approved camera and loaded model in memory. A direct visit uses the first lesson’s completed profile or Scout. The learner can load the model or choose one of two clearly labeled recorded examples. Keep those answers in sync with the exact sample requests and pinned model. A mismatched response stops before any checkout.

The build runs the [camera connector](../labs/bring/bring/shopping.py) on the repository’s verified and retry callbacks, verifies all three reports and embeds them with the guide. [The guide](playground/trials.js) runs the same shopper decision as the first two lessons. Each tool call selects the matching observation from the reports. A price above budget must produce no calls. For a camera over budget, an explicit simulated sale allows a separate check of the missing receipt. Only the lesson’s price and camera selection come from the browser. The store reports retain the connector’s generic camera order.

[The checks](check_llm.py) cover transfer from an imported shopper, wrong answers, two receipts, recovery, the live and recorded routes, mobile layout and both report downloads. The downloaded lesson report omits the learner’s name, request and free-form reply. Its nested store reports are standard Winnilab shopping records. The browser check uses an offline worker double. For a live check, complete a wildlife request, continue to testing, choose Pocket as a deliberate mismatch, then retry with Zoom and inspect both receipts before testing the fix.

## Deploy your agent

[Lesson four](https://arielsmoliar.github.io/Winnilab/deploy.html) builds a personal GitHub Pages demo from the browser shopper. The passing report and display name transfer through session storage in the same tab. A learner who switches hosts can import the original JSON. The import compares the store records with the build’s three verified scenarios and checks the budget, match and outcomes. This is a compatibility check. A report does not authenticate the learner or prove which code ran.

The [deployment guide](playground/deploy.js) only embeds the public display name, budget and a version label into the prepared HTML template. The [standalone shopper](playground/agent.html) shares the model worker, [prompt and reply validator](playground/camera-model.js) and checkout rules. The live [example](https://arielsmoliar.github.io/Winnilab/shopper.html) uses Scout at $150. Browser inference requires an initial network download. No API credential or real checkout is involved. Publishing happens in the learner’s own GitHub account.

Run [deployment checks](check_deploy.py) through the site suite. Also open the exported file over HTTP and run Travel, Lost reply and Approve simulation with the real model. Look for Pocket, R-1 and one order. The code shown on success identifies the version and test result. It is a learner-reported check, not an independent uptime check. Use a private browser window to confirm the public link before sharing it.

## Monitor and improve your agent

[Lesson five](https://arielsmoliar.github.io/Winnilab/monitor.html) uses a voluntary feedback code. The shopper never sends it automatically. The visitor picks a rating and can privately copy the version, a random run identifier, outcome, elapsed seconds and rating. The wait includes the first model download. Each run can contribute once per version. Treat the codes as unverified observations. There is no traffic count, visitor tracking, or uptime measurement.

The [monitor](playground/monitor.js) retains the active comparison in local browser storage. Start over removes it. The handoff uses the deployment lesson’s tab or reads only validated settings from an exported index.html. Owners with an older deployment can replace their file with a feedback-enabled build in the Collect step. Practice data is separate. The download summarizes counts and median wait times by version, excluding individual codes.

Match, cost, checkout and speed feedback lead to different changes in the [shopper](playground/agent.js). Each preview shares the original spending and receipt checks. Feedback is excluded from the exported site. Keep a backup before publishing. Run [the browser tests](check_monitor.py) for all four changes, then try the real model with Travel and Lost reply. Rate checkout as unclear and try the new explanation. Check the original and updated codes against their respective versions.

## Homepage paths

The [homepage](playground/home.html) links to two [interactive previews](paths.html). Enterprises can open `support.html` and developers can open the checkout dialog at `index.html#checkout` or start the guided builder. The demand buttons use the same normal and rush results as the simulator for one generalist, one specialist and threshold 80. The selected demand follows the visitor into the simulator. The cost report has its own example settings.

The agent and store views show the first three calls from the verified camera replay. The tester link `study.html?brief=1` bypasses these previews so the store record stays hidden until the tester makes a choice. [Browser checks](check_paths.py) cover the two paths on mobile and desktop.

## Customer support simulator

[Try a rush of requests](https://arielsmoliar.github.io/Winnilab/support.html). Change the number of generalists from one to two, then compare resolutions, staff time and how many people left. Choose a single request type to check its service targets. Copy link always uses the public simulator address with the settings and request type. Local file paths and query parameters stay private. The CSV covers all five types and totals for the selected setup.

[The builder](support.py) runs the [fictional M27 support example](../labs/deployment/SIMULATION.md) across three arrival or staffing conditions, three generalist counts, two specialist counts and three confidence thresholds. Every setup uses the same 100 cases in three modes. The page embeds aggregate results only and works offline. These are scripted alternatives for the same cases. Never pool the 54 setups as independent observations or use them to forecast staffing cuts.

When changing the model, check the wording, service thresholds and pinned source link in the page. Rebuild and run the browser suite below. It exercises every combination, keyboard controls, filtering, share links, reset and CSV downloads.

## Updating the agent comparison

The first table in [the report](../docs/benchmark.md) supplies the page counts. The builder checks the totals and writes the aggregate download. Keep the observed lookup denominators separate from the assigned counts. Verify every change against the scored store records before publishing. Keep order logs, app captures and access details private.

## External sessions

Share the [first-time tester brief](https://arielsmoliar.github.io/Winnilab/test.html) before showing any results. The launch link opens the browser exercise with short task reminders. The optional Python task follows the camera exercise. A visit without `?brief=1` stays self-guided. Step reminders use the tab’s browser history and send no analytics. Print the page to save a one-page handout. Keep tester notes private. The brief contains no tracking or form of its own.

## First test

The [browser test](https://arielsmoliar.github.io/Winnilab/#checkout) starts with one camera and a missing reply. [Run in Python](https://arielsmoliar.github.io/Winnilab/#python) opens the starter directly. Open **Check your results** to see the Python output and verification command. The builder verifies all three branches, embeds their receipts and results in the homepage, and writes the full case to both `camera-replay.json` and `demos/camera-replay.json`. The demo works offline. **Reset** clears the selected policy in the current tab.

The [study page](https://arielsmoliar.github.io/Winnilab/study.html) preserves the longer walkthrough and the feedback form. Links ending in `#feedback` and `?brief=1` still work from the homepage. While `FEEDBACK_API` is empty, the send button is hidden and the form explicitly offers local notes. With the write-only service configured, sending a note requires an explicit action on the public page. Each submission contains the camera scenario, the choice (or none), a note up to 1,000 characters and a random retry ID. Saving a text file is local. Opening a public GitHub issue is a separate action.

For a fresh check, download the camera ZIP and JSON from the Python section. Save `camera-replay.json` beside the extracted `camera.py`. Run `python3 camera.py` and `python3 camera.py camera-replay.json`. Expect two receipts for the failing retry and one for each repair. Run `python3 camera.py --stock 1` to distinguish a blocked retry from a safe decision. Compare with `--stock 4`. The older `winnilab-starter.zip` remains unchanged for M24 release verification.

Existing links to `demos/first-camera.json` still return the same replay. Pass an older filename or a renamed duplicate in quotes, for example `python3 camera.py "camera-replay (1).json"`. Leave the service configuration in `labs/bring/services/camera.json` unchanged.

## M24 preview

Open `grok-bot.html` to share the camera case directly, including preview metadata. [Tutorial 27](../docs/tutorials/27-agent-security.md) is at `agent-security.html`. The public guide links to the revision used for the preview. Open `demos/m24-debugger.html#camera` for the featured checkout or `demos/m24-debugger.html` for the day 12 comparison. The [standalone builder](../labs/security/debugger.py) generates the same self-contained HTML for the site and camera starter. The M24 release ZIP keeps its [original JSON comparison](m24-compact.js) for release verification. Regenerate the checked-in copy with `python3 -I -S labs/security/debugger.py docs/demos/m24-debugger.html`. Run the [browser evidence checks](../labs/security/DEBUGGER.md#reproduce-the-browser-evidence) before publishing.

Open `play.html` from the build. [The preview builder](quickstart.py) runs the two local simulation modules, embeds their records in the page and packages an explicit list of source files in `winnilab-starter.zip`. The zip includes a [quick start](../docs/quickstart.md). Verify a fresh extraction with `python3 play.py` before publishing. The [browser checks](check.py) compare displayed decisions and spending with the generated evidence.

## Check the site

Use the [contributor environment](../CONTRIBUTING.md#run-the-core-tests) with Playwright and Chromium installed. Set `WINNILAB_CHROMIUM` for a custom Chromium executable.

```sh
python site/check.py
```

Review the desktop and phone layouts, follow each lesson’s controls and try navigating by keyboard. Confirm that the issue form opens without submitting a report. The site has no analytics, sign-in or upload endpoint. Share only synthetic records.

## Publish an update

GitHub Pages serves the root of `gh-pages`. Build into a fresh `dist/site` and check the generated files. To update the published branch, clone it separately, copy only the reviewed output including `.nojekyll`, remove any retired pages from that clone, and review the staged diff before committing. Keep the source changes on `main`. Do not publish the repository root or a personal browser profile.

After the Pages deployment succeeds, run `python site/check.py https://arielsmoliar.github.io/Winnilab/`. The site and Python release have independent publication steps.

Render [the GitHub banner](playground/banner.html) at 1440 × 599 CSS pixels with a scale factor of 1 after the font loads to refresh `docs/images/winnilab.png`. It uses the same `docs/images/winni-hills.png` as the homepage. Keep `banner.svg` for the booking comparison in the study.

The debugger and lab headers use a 96 px copy of the same illustration in `src/winnilab/viewer/winni.png`. The local servers serve this packaged file. The offline exporters embed it in both the header and browser icon. When changing the portrait, refresh both sizes, rebuild the packages, regenerate the demos and recapture the screenshots before publishing. The browser check compares every standalone demo with the packaged PNG.

## Bring your own workflow

Build the site and open `dist/site/workflow.html`. The [guide](playground/workflow.js) runs entirely in one tab. The [English parser](playground/workflow-language.js) uses rules to extract a sequence of up to 12 actions, worker types, batch size, timings and one disruption. Separate actions with “then” or a newline. Check the draft for inferred settings. Changing the unit in the editor keeps the numbers unchanged.

The [event model](playground/workflow-model.js) schedules up to 100 items with up to 24 agents and 24 people. Each worker type shares a first-in, first-out queue. A timer occupies no worker. A frequency of 3 runs a step for items 3, 6, 9 and so on. Conditional branches, prices, model quality and real services are outside this simulation. Each experiment varies a single setting against the original run.

A disruption affects the first attempt only. A lost reply records an effect, a failed action records none, and a slow action adds time. A retry runs once. A check takes one agent for one time unit, assumes a reliable record and retries only if the action never happened. Paused items stop without completing. An item meets the goal when it finishes without a duplicate and within its optional time limit, measured from its arrival. Batch time ends at the last finish or pause.

The JSON export contains both plans, events, item histories and metrics, including any text used in action names. Opening the file loads the changed plan only and recomputes its results on the next run. Use fictional or anonymized inputs. Run `python site/check.py` for [browser and event tests](check_workflow.py).

## Swarm Lab

Open `dist/site/swarm.html` after building. The [seven-step guide](playground/swarm.js) runs the [discrete-event model](playground/swarm-model.js) locally. Large batches use a browser worker where available. The lab simulates timing and information sharing with fictional inputs. It does not invoke real agents or measure LLM quality, cost, network failures or production capacity.

1. Pick customer support, invoice reconciliation, IT rollout or order fulfillment. The starting sizes range from 4 agents and 6 cases to 10,000 agents and 100,000 cases.
2. Set total agents and coordinators. A coordinator takes one second to delegate a case. The same pool combines results when all three answers are ready. All roles take the oldest ready assignment, breaking ties by insertion order. The earliest available agent wins, with ties going to the lowest ID. Dedicated workers split as evenly as possible across three tasks. Extra workers go to earlier tasks. A shared queue lets any worker do any task at the same speed.
3. Set the number of cases, arrival rate and task times. Cases enter in groups each second starting at zero. A zero rate means one burst. Parallel tasks become ready together after delegation. Serial tasks wait for their predecessor to finish.
4. Set a target and one instruction change. Zero disables the change. Private copies capture instructions when delegation finishes and take one second to combine. Shared records are read when task three starts and checked again at the start of combining. Combining takes two seconds with a shared record, plus two more for a correction. Changes at the exact read time count as current.
5. Inspect the results. A case passes when its instruction matches the version at the start of combining and it finishes within its own target from arrival. Late and outdated counts can overlap. The 95th percentile uses nearest rank. Utilization divides total busy seconds by elapsed seconds times configured agents. Individual wait times may overlap. The timeline shows absolute seconds from the start of the batch.
6. Change one setting while keeping the incoming cases, task times, target and update fixed.
7. Compare the results. Save a JSON report with the selected case, export per-agent and per-case CSVs or adopt the changed run as the next baseline. Agent IDs belong to each run. Reallocating roles may assign the same ID a different job.

The [browser checks](check_swarm.py) cover small hand-calculated cases, the maximum enterprise workload, individual lookups, input validation, comparisons, reset and export totals. Run them with `python site/check.py`.

## Production trace import

Open `dist/site/trace.html` after building. The [guided experience](playground/trace.js) works without a server. Start with the five-call example, or use a sanitized file you are authorized to examine. Remove secrets, identifiers and payloads before import. Choose a single run, confirm the timeline, step through starts and finishes, then change one duration and compare the results.

### Accepted inputs

The [timing importer](playground/trace-model.js) accepts up to 10 MiB and 20,000 rows across runs. Each run can span up to seven days. Use complete calls and one clock across the run. These are supported subsets of the formats.

- **OpenTelemetry JSON** uses `resourceSpans[].scopeSpans[].spans[]` with hexadecimal trace and span IDs. Use quoted decimal nanoseconds for `startTimeUnixNano` and `endTimeUnixNano`. Include `parentSpanId` where available. Unsafe numeric timestamps are rejected.
- **LangSmith** takes a `runs` array or individual rows with `trace_id`, `id`, `start_time` and `end_time`. Include `parent_run_id` or `parent_run_ids`. **Langfuse** takes a `data` or `observations` array or individual rows with `traceId`, `id`, `startTime`, `endTime` and optional `parentObservationId`. Use ISO timestamps with time zones.
- **Winnilab Studio** reads `winnilab-studio-trace/1` attempt times and outcomes. Each operation is treated as a run. This view does not reconcile a ledger. See the [evidence guide](../labs/evidence/STUDIO.md) for that workflow.
- **Simple CSV, JSON or JSON Lines** requires `name`, `start_ms` and `end_ms` relative to the same clock. Optional string `trace_id` groups calls. Use `status` of `ok`, `error` or `timeout`. Unrecognized statuses are shown as unknown. Use one CSV record per line. The optional [local Python recorder](playground/record_trace.py) writes a new JSON file in the current directory. Run it with Python 3.9 or later for a small offline example.

### Reading results

The recording window spans all imported rows in the selected group. The replay uses calls with no recorded children and measures from the earliest such start to the latest finish. Gaps count, concurrent time only counts once, and parent spans are excluded. Missing parents can indicate an incomplete export. Hidden names can be revealed locally. The guide never invokes a recorded action.

In the experiment, either keep other start times fixed or move subsequent calls that started at or after the selected call’s recorded end by the duration difference. Overlapping calls keep their timing. Outcomes stay as recorded. The simulation cannot infer dependencies, prove business effects or predict whether changing a timeout would prevent a retry.

The downloadable replay JSON stores relative timings, normalized statuses, the selected call index, settings and a summary. Reopening it recomputes results. Original names, IDs, metadata, payloads and absolute timestamps are excluded. Timing patterns can still identify a run, so inspect exports before sharing. [Browser tests](check_trace.py) cover local examples, invalid input, privacy, nanosecond precision, replay and comparisons in `python site/check.py`.

## PR Review Lab

[Run the guided lab](https://arielsmoliar.github.io/Winnilab/pr-review.html) or inspect the [queue model](playground/review-model.js). The page uses memory in the current tab. It never reads a repository. The optional JSON export contains the input rows and all four runs.

Use one row per PR without a header, e.g. `Cart,30,12` for 30 minutes of coding and 12 minutes checking code. Use consistent, anonymous area names of up to 24 characters, whole minutes from 1 through 1440 and up to 100 rows. Exclude time spent waiting, reading context and switching areas from the check duration.

- The next free agent takes the next row. Coding and note preparation occupy that agent. A human can start as soon as the PR is ready and a reviewer is free.
- Baseline uses code only and oldest first. The other runs change just the note, just the ordering, or both. Context savings are capped at the baseline context time. Changing code areas adds a separate cost. Shortest first assumes known check durations. The priority threshold promotes the oldest waiting PR at the next opportunity.
- Wait runs from ready to review start. The 90th percentile uses nearest rank. Elapsed time ends with the last review. Total reviewer minutes add up context, switching and checks across all reviewers.
- The model assumes independent PRs, continuous availability and one human check per change. It does not model dependencies, test pipelines, rework, defects or release time. Calibrate assumptions before drawing conclusions.

[Browser checks](check_review.py) exercise the default replay, custom timings, queue ordering, priority threshold, exports and reset. Run them with the rest of the site via `python site/check.py`.
