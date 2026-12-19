// This is a replay of verified simulations, with no purchase or upload endpoint.
(() => {
  const get = id => document.getElementById(id);
  const evidence = get("first-runs").textContent;
  const runs = JSON.parse(evidence).branches;
  if (location.protocol === "file:") {
    get("save-case").href = URL.createObjectURL(new Blob([evidence], {type:"application/json"}));
  }
  const lines = get("paper-lines");
  const initial = lines.cloneNode(true);
  const actions = document.querySelectorAll("[data-policy]");
  const explanation = {
    unchanged: "The first purchase went through. The order history was out of date, so buying again created a second order. Try checking again.",
    "verify-first": "The next check found the original receipt. The agent stopped before buying a second camera.",
    idempotent: "The agent tried to buy again. The store recognized the same order and returned its first receipt instead of charging twice."
  };
  const labels = {unchanged:"Buy again", "verify-first":"Check the order again", idempotent:"Repeat with duplicate protection"};
  const initialMessage = get("finding").textContent;
  const initialTotal = get("store-total").textContent;
  let choice = null;

  function show(policy) {
    choice = policy;
    const run = runs[policy];
    for (const button of actions) button.setAttribute("aria-pressed", String(button.dataset.policy === policy));
    get("store-fix").hidden = get("reset-choice").hidden = !run;
    get("perspective").textContent = run ? "What the store recorded" : "What the agent sees";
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
      get("finding").textContent = verdict + explanation[policy];
      get("finding").setAttribute("aria-label", total + ". " + get("finding").textContent);
      get("store-total").dataset.verdict = run.result.verdict;
      get("store-fix").textContent = policy === "idempotent" ? "Try again without protection" : "Try again with duplicate protection";
      if (matchMedia("(max-width: 820px)").matches) {
        get("store-fix").scrollIntoView({block:"nearest"});
      }
    } else {
      lines.replaceChildren(...initial.cloneNode(true).childNodes);
      get("store-total").textContent = initialTotal;
      delete get("store-total").dataset.verdict;
      get("finding").removeAttribute("aria-label");
      get("finding").textContent = initialMessage;
      actions[0].focus();
    }
  }
  for (const button of actions) button.addEventListener("click", () => {
    const policy = button.dataset.policy;
    show(policy === "idempotent" && choice === policy ? "unchanged" : policy);
  });
  get("reset-choice").addEventListener("click", () => show(null));

  const systems = document.querySelectorAll("[data-python]");
  for (const button of systems) button.addEventListener("click", () => {
    for (const item of systems) item.setAttribute("aria-pressed", String(item === button));
    const python = button.dataset.python;
    get("first-command").textContent = python + " labs/security/forks.py matrix";
    get("version-command").textContent = python + " --version";
    get("verify-command").textContent = python + " labs/security/forks.py verify camera.json";
    get("copy-status").textContent = "";
  });
  get("copy-first").addEventListener("click", async () => {
    const command = get("first-command");
    try {
      await navigator.clipboard.writeText(command.textContent);
      get("copy-status").textContent = "Command copied.";
    } catch {
      const range = document.createRange();
      range.selectNodeContents(command);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      get("copy-status").textContent = "Use your device’s Copy command on the selected text.";
    }
  });

  get("save-notes").addEventListener("click", () => {
    const text = [
      "Winnilab camera test", "Use fictional details only. Leave out names, keys, private links and logs.",
      "Last browser choice · " + (labels[choice] || "No choice yet"),
      "Browser or Python version", "", "What I tried", "", "What I expected", "", "What happened", "", "Where I got stuck", ""
    ].join("\n");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([text], {type:"text/plain"}));
    link.download = "winnilab-feedback.txt";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    get("notes-status").textContent = "Fill in the text file on your device. Nothing was submitted.";
  });
})();
