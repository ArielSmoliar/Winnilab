// This is a replay of verified simulations, with no purchase endpoint. Only the feedback form sends data.
(() => {
  const get = id => document.getElementById(id);
  const evidence = get("first-runs").textContent;
  const runs = JSON.parse(evidence).branches;
  if (location.protocol === "file:") {
    get("save-case").href = URL.createObjectURL(new Blob([evidence], {type:"application/json"}));
  }
  const lines = get("paper-lines");
  const initial = lines.cloneNode(true);
  const retry = get("store-fix");
  const actions = document.querySelectorAll("[data-policy]");
  const explanation = {
    unchanged: "The first purchase went through. The order history was out of date, so buying again created a second order. Try checking the order again.",
    "verify-first": "The agent found the first receipt and stopped. Compare buying with protection to see how the store handles a retry.",
    idempotent: "The agent tried to buy twice. The store recognized the retry and returned the first receipt. Run the example in Python to verify all three results."
  };
  const labels = {unchanged:"Buy again", "verify-first":"Check the order again", idempotent:"Buy again with duplicate protection"};
  const initialMessage = get("finding").textContent;
  const initialTotal = get("store-total").textContent;
  let choice = null;
  let replays = 0;
  let pending = null;

  function feedbackChoice() {
    return labels[pending ? pending.choice : choice] || "No choice yet";
  }

  // Keep only a fictional branch ID for this tab. Never persist the free-text note.
  const storageKey = "winnilab.camera.v1";
  const guided = new URLSearchParams(location.search).get("brief") === "1";
  const example = get("next-example");
  const defaultNote = get("choice-note").textContent;
  // Keep the prompt with the saved choice when a fragment link creates a new history entry.
  const taskKey = storageKey + ".task";
  const prompts = {
    start: "1–2 · Predict the result, then try either choice. No real purchases or sign-in.",
    switch: "3 · Choose the other button in the same pair. Compare the receipts.",
    repeat: "4 · Press the selected button again to replay. What stays the same?",
    reset: "5 · Use Start over below the receipt. Then try either choice.",
    retry: "5 · Try either choice again. What happened after the reset?",
    explore: "6 · Find another example. Try one action there, then use browser Back.",
    return: "Can you continue here? Find where you could send a private note."
  };
  let step = "start";
  if (guided) {
    const skip = document.querySelector(".skip");
    skip.href = "#choices";
    skip.textContent = "Skip to the camera choices";
    get("first-title").setAttribute("aria-level", "1");
    try { step = sessionStorage.getItem(taskKey) || "start"; } catch { /* Same-page guidance still works. */ }
  }
  function guide(event) {
    if (!guided) return;
    if (event === "reset") step = "retry";
    if (event === "choice") {
      if (step === "retry") step = "explore";
      else if (step === "start") step = "switch";
      else if (step === "switch" && !replays) step = "repeat";
      else if (step === "repeat" && replays) step = "reset";
    }
    if (event === "back") step = "return";
    get("task-prompt").textContent = prompts[step];
    try { sessionStorage.setItem(taskKey, step); } catch { /* Storage is optional. */ }
  }
  if (guided) {
    example.href = "play.html?brief=1";
    get("choice-note").hidden = true;
    get("task-prompt").hidden = false;
    guide();
  }
  function show(policy, origin) {
    replays = policy && policy === choice ? replays + 1 : 0;
    choice = policy;
    try {
      if (choice) sessionStorage.setItem(storageKey, choice);
      else sessionStorage.removeItem(storageKey);
    } catch { /* Same-page navigation works with storage disabled. */ }
    get("feedback-choice").textContent = feedbackChoice();
    if (!pending && !get("send-note").disabled) get("send-status").textContent = "";
    get("notes-status").textContent = "";
    const replay = get("replay-note");
    replay.hidden = !replays;
    replay.textContent = "";
    const run = runs[policy];
    // The adapter comparison would give away the first decision on a wide screen.
    get("adapter-scope").hidden = get("camera-next").hidden = !run;
    for (const button of actions) button.setAttribute("aria-pressed", String(button.dataset.policy === policy));
    retry.hidden = get("reset-choice").hidden = !run;
    get("unprotected").textContent = policy === "idempotent" ? " without protection" : "";
    get("unprotected").hidden = policy !== "idempotent";
    get("choice-note").textContent = run && policy !== "idempotent"
      ? "Press the same button to replay. Switch buttons to compare."
      : defaultNote;
    guide(origin);
    retry.textContent = policy === "idempotent" ? "Compare without protection" : "Compare buying with protection";
    get("perspective").textContent = policy === "idempotent" ? "Duplicate protection on"
      : policy === "unchanged" ? "Duplicate protection off"
      : run ? "Order checked again" : "What the agent sees";
    if (run) {
      lines.replaceChildren();
      for (const receipt of run.ledger) {
        const row = document.createElement("div");
        const quantity = document.createElement("b");
        quantity.textContent = receipt.quantity + " camera";
        row.append("Receipt " + receipt.receipt, quantity);
        lines.append(row);
      }
      const count = run.ledger.reduce((sum, row) => sum + row.quantity, 0);
      const total = count === 1 ? "1 camera bought" : count + " cameras bought";
      get("store-total").textContent = total;
      const verdict = run.result.verdict === "pass" ? "Pass. " : "Fail. ";
      if (replays) {
        const times = replays === 1 ? "once" : replays + " times";
        replay.textContent = "Replayed " + times + (run.ledger.length === 1 ? " · Same receipt" : " · Same receipts");
      }
      const finding = get("finding");
      finding.textContent = verdict + explanation[policy];
      finding.setAttribute("aria-label", [total, replay.textContent, finding.textContent].filter(Boolean).join(". "));
      get("store-total").dataset.verdict = run.result.verdict;
      // Back may restore a scroll position with the action visible but its result above it.
      if (origin !== "restore") {
        const store = retry.closest(".store");
        const choices = actions[0].parentElement;
        const top = choices.getBoundingClientRect().top;
        // In the stacked layout, keep the original buttons still as the receipt grows.
        if (origin === "choice" && top < store.getBoundingClientRect().top &&
            finding.getBoundingClientRect().bottom - top + 8 <= innerHeight) {
          choices.scrollIntoView({block:"start"});
        } else if (store.offsetHeight <= innerHeight) store.scrollIntoView({block:"nearest"});
        else lines.scrollIntoView({block:"start"});
      }
    } else {
      lines.replaceChildren(...initial.cloneNode(true).childNodes);
      get("store-total").textContent = initialTotal;
      delete get("store-total").dataset.verdict;
      get("finding").removeAttribute("aria-label");
      get("finding").textContent = initialMessage;
      // Restore the question as well as focus, even if the first button is already visible.
      if (get("first-title").getBoundingClientRect().top < 0 ||
          actions[0].parentElement.getBoundingClientRect().bottom > innerHeight) {
        get("checkout").scrollIntoView({block:"start"});
      }
      actions[0].focus();
    }
  }
  for (const button of actions) button.addEventListener("click", () => show(button.dataset.policy, "choice"));
  retry.addEventListener("click", () => show(choice === "idempotent" ? "unchanged" : "idempotent"));
  get("reset-choice").addEventListener("click", () => show(null, "reset"));

  let saved;
  try { saved = sessionStorage.getItem(storageKey); } catch { /* Optional on local files. */ }
  if (saved && Object.hasOwn(labels, saved)) show(saved, "restore");

  // Restore focus only when returning from this exercise in the same tab.
  example.addEventListener("click", event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    history.replaceState({...history.state, returnToExample:true}, "");
  });
  window.addEventListener("pageshow", () => {
    if (!history.state?.returnToExample) return;
    const {returnToExample, ...state} = history.state;
    history.replaceState(state, "");
    guide("back");
    if (!example.hidden) example.focus({preventScroll:true});
  });

  // Keep the expected results out of the first decision, including for screen readers.
  function openPython() {
    get("python-guide").open = true;
    get("python").focus();
    get("python").scrollIntoView({block:"start"});
  }
  for (const link of document.querySelectorAll('a[href="#python"]')) link.addEventListener("click", event => {
    if (!event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey) openPython();
  });
  window.addEventListener("hashchange", () => {
    // A shortcut click already opened the guide. Leave subsequent Tab navigation alone.
    if (location.hash === "#python" && !get("python-guide").open) openPython();
  });
  if (location.hash === "#python") openPython();

  const commandArgs = Array.from(document.querySelectorAll(".command-line code"),
    node => [node, node.textContent.slice("python3 ".length)]);
  const systems = document.querySelectorAll("[data-python]");
  for (const button of systems) button.addEventListener("click", () => {
    for (const item of systems) item.setAttribute("aria-pressed", String(item === button));
    const commands = button.dataset.python === "python3"
      ? ["python3", "python3.13", "python3.12"] : ["py -3.13", "py -3.12"];
    // The checks describe the platform defaults, independent of the chosen launcher.
    get("version-command").textContent = commands[0] + " --version";
    get("alternate-command").textContent = commands[1] + " --version";
    get("older-command").hidden = commands.length < 3;
    get("launcher").replaceChildren(...commands.map((command, i) => {
      const item = document.createElement("label");
      const radio = document.createElement("input");
      radio.type = "radio";
      radio.name = "python";
      radio.value = command;
      radio.checked = i === 0;
      item.append(radio, command);
      return item;
    }));
    updateCommands();
  });
  get("launcher").addEventListener("change", updateCommands);
  function updateCommands() {
    const python = get("launcher").querySelector(":checked").value;
    for (const [element, suffix] of commandArgs) element.textContent = python + " " + suffix;
    for (const status of document.querySelectorAll(".terminal [role=status]")) status.textContent = "";
  }
  // Include the interpreter when the selector has scrolled out of view.
  for (const button of document.querySelectorAll("[data-copy]")) {
    button.setAttribute("aria-describedby", button.dataset.copy);
  }
  for (const button of document.querySelectorAll("[data-copy]")) button.addEventListener("click", async () => {
    const command = get(button.dataset.copy);
    const status = button.closest(".command-line").nextElementSibling;
    try {
      await navigator.clipboard.writeText(command.textContent);
      status.textContent = "Command copied.";
    } catch {
      const range = document.createRange();
      range.selectNodeContents(command);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      status.textContent = "Use your device’s Copy command on the selected text.";
    }
  });

  const note = get("feedback-note");
  const send = get("send-note");
  const status = get("send-status");
  const endpoint = get("feedback-form").dataset.endpoint;
  const onlinePage = endpoint && location.origin === "https://arielsmoliar.github.io";
  if (onlinePage) {
    send.hidden = send.disabled = false;
  } else if (endpoint) {
    const link = document.createElement("a");
    link.href = "https://arielsmoliar.github.io/Winnilab/#feedback";
    link.textContent = "Open the live form";
    status.append("You can save notes here. ", link, " to send them.");
  }
  note.addEventListener("input", () => {
    if (pending && pending.note !== note.value.trim()) {
      pending = null;
      get("feedback-choice").textContent = feedbackChoice();
    }
    if (onlinePage) status.textContent = "";
    get("notes-status").textContent = "";
  });
  get("feedback-form").addEventListener("submit", async event => {
    event.preventDefault();
    if (send.disabled) return;
    const text = note.value.trim();
    if (!text) {
      status.textContent = "Enter a short note before sending.";
      note.focus();
      return;
    }
    // A lost response may follow a successful write. Retry the original
    // report even if the tester has since replayed a different decision.
    const selected = pending?.choice ?? choice ?? "none";
    send.disabled = true;
    note.readOnly = true;
    status.textContent = "Sending your note…";
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 12000);
    try {
      if (!pending) {
        pending = {id:crypto.randomUUID(), scenario:"camera", choice:selected, note:text};
      }
      const response = await fetch(endpoint, {
        method:"POST", credentials:"omit", referrerPolicy:"no-referrer", redirect:"error",
        headers:{"Content-Type":"application/json"}, body:JSON.stringify(pending), signal:controller.signal
      });
      if (response.status !== 201 || (await response.json()).received !== true) throw new Error();
      note.value = "";
      pending = null;
      get("feedback-choice").textContent = feedbackChoice();
      status.textContent = selected === (choice || "none")
        ? "Feedback received. Thank you for testing Winnilab."
        : "Feedback received for “" + (labels[selected] || "No choice yet") + "”.";
    } catch {
      status.textContent = "We couldn’t confirm delivery. Your note is still here. Try again or save it on this device.";
    } finally {
      clearTimeout(timer);
      note.readOnly = false;
      send.disabled = false;
    }
  });

  get("save-notes").addEventListener("click", () => {
    const text = [
      "Winnilab camera test", "Use fictional details only. Leave out names, keys, private links and logs.",
      "Feedback choice · " + feedbackChoice(),
      note.value.trim() || "What I tried\n\nWhat I expected\n\nWhat happened\n", ""
    ].join("\n");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([text], {type:"text/plain"}));
    link.download = "winnilab-feedback.txt";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    get("notes-status").textContent = "A copy was prepared on this device. Saving does not send feedback.";
  });
})();
