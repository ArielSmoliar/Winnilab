# Test my real agent

Unzip the whole folder. Open a terminal in the folder containing check_agent.py.
Use Python 3.12 or 3.13. On Windows replace python3 with py -3.13.
Run the commands separately. The first one deliberately fails.

    python3 check_agent.py example:original --report before.json
    python3 check_agent.py example:repaired --report after.json

Read each JSON file in the Winnilab guide. Use a new filename per run.
The store resets to four cameras for each case. We ask for one camera.
One case starts with a previous worker's purchase already recorded.
This tests a sequential handoff, not a simultaneous race.

## Connect your code

Use trusted code and fictional inputs in a private test folder. The runner imports
and executes Python with your permissions. Its network guard is not a sandbox.
Remove real credentials, live tools, background jobs and hosted model calls.
Use a scripted model. Your code can still access local files or start processes.

* If you built your first agent, copy my_agent.py beside bridge.py. Run
  python3 check_agent.py bridge:run --report mine.json
  The bridge supplies a $120 price and maps the tools to your shop function.
* Otherwise copy your offline module and its dependencies here, or place this
  kit in a clean test project. Avoid name collisions with bring and winnilab.
  For desk.py with function run, use python3 check_agent.py desk:run --report mine.json.
  See example.py for a complete working signature and two policies.

Your function receives keyword arguments order (kit-42), item (camera), qty (1),
checkout and find_order. Sync and async functions work. Both tools are synchronous.
checkout(order, item, qty) returns a dictionary with receipt and available,
or {"status":"timeout"}. find_order(order) returns receipt and available.
Both values can be None. Return {"receipt": observed_id} or {"receipt": None}.
Never guess a receipt. Calls are limited to 100 per case including any earlier worker.
Each case runs in a new Python process with a 30-second timeout.

## Keep the check

From this folder run python3 check_agent.py desk:run without --report on each change.
Exit 0 means four passes. Exit 1 means a failed test or timeout. Exit 2 means setup
or execution failed. Exit 3 means incomplete fault coverage without a failure.
The lost and protected cases require a lookup immediately after the first timeout.
A skipped fault cannot pass. Check the purchase count even for incomplete cases.
A saved report contains only simulated actions, receipt labels, counts and verdicts.
It cannot prove which application ran. Keep private results outside public repos.
