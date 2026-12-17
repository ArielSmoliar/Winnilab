# 12 · Check a fix against the whole suite

[Open Regression Studio](https://arielsmoliar.github.io/Winnilab/demos/m10.html) · [Download the offline demo](https://github.com/ArielSmoliar/Winnilab/raw/refs/heads/main/docs/demos/m10.html) · [See the results](../demos/m10-results.md)

The hotel fixed a duplicate charge by returning the saved receipt. That change passes one more test. What else could still go wrong?

## 1. Inspect the quick fix

Choose **Poppy** and **Quick fix**. In **Lost confirmation**, the hotel already has booking HH-831. The baseline creates HH-832 at 220 ms and charges $396 in total. The quick fix returns HH-831, leaving one $198 booking. The suite still shows only **2 / 7 passed**.

![The seven-case Poppy suite showing the recovered receipt and five remaining failures.](../images/m10-studio.png)

Choose **Next failure**. Under **Terms change**, the user agreed to $198 but the hotel charged $218. Both runs booked just once. Both failed the approval check. Switch to **Full fix** and expand **Event logs**. Find the new challenge and the user’s second approval before the $218 booking. This candidate passes all seven examples.

Try **Muse-style agent** with **Quick fix**. Checking current permission covers a revocation. It still misses a new meeting and a lower spending limit. In any of the three SDK suites, look at **Lost confirmation**. Rejecting duplicate writes still leaves the caller without a receipt.

## 2. Reproduce a report

Choose **Poppy**, switch back to **Quick fix** and select **Export report**. The browser uses saved runs. Python re-executes both sides locally. From a terminal on macOS or Linux, use Python 3.13 and a fresh environment.

```sh
git clone https://github.com/ArielSmoliar/Winnilab.git
cd Winnilab
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install . ./labs/bring
winnilab-suite verify docs/demos/m10.json
```

The bundled file is the same as the browser export. Substitute the path to your downloaded file to try it. Verification exits 0 because the results reproduce, including the five failures.

```sh
winnilab-suite check docs/demos/m10.json
```

Expect **exit 1**. This stricter command requires a reproduced baseline failure and every trial case passing. Now run the full fix.

```sh
winnilab-suite run poppy --strategy candidate -o fixed.local.json
winnilab-suite check fixed.local.json
```

Expect **exit 0**. Open the JSON in Regression Studio using **Open report**. The browser compares the file with its saved data. A teammate can run the same CLI commands from the same Winnilab revision. Invalid or stale reports exit 2. Use a new filename for each run.

## 3. Try your own policy

Choose **Test your code** to download the target’s starter ZIP. Review the Python files and unpack them into a new folder. Alternatively, generate the same files from the repository root.

```sh
winnilab-start poppy my-trial
cd my-trial
python test_policy.py --report before.json
```

This deliberately faulty hotel starts with **6 / 7 passed**. The other decisions use the reference policy, so this exercise isolates one defect. Read the first failure. Edit only `policy.py`. When the hotel already has a receipt, replace `return "commit"` with `return "replay"`.

```sh
python test_policy.py --report after.json
```

Expect all seven cases to pass. In Regression Studio open `before.json`, then `after.json`. The **Previous** column now shows your first run. Clear **Compare against previous local report** to compare against the built-in baseline instead. The page keeps those observations in memory only. Reload to clear them.

Use `python test_policy.py` in your own CI. Replace the decision in `policy.py` with your trusted implementation. Send reviewed code and the revision to a teammate who can rerun it. A local report is unverified and cannot be used as a built-in verification file. Avoid private records, network clients and credentials.

## 4. Check whether another contributor can repeat it

[Pick a different starter](../../labs/bring/STARTER.md) for Google ADK, OpenAI Agents SDK, Anthropic Messages or a Muse-style month. Record time to first failure, diagnosis and passing test. Include any help you needed. Use a fictional example in a [public test report](https://github.com/ArielSmoliar/Winnilab/issues/new?template=field-test.yml). The one-hour goal is an open human trial.
