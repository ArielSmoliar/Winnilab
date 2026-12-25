(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const defaults = () => ({
    agents: 5, reviewers: 2, count: 24, source: "example",
    rows: "Cart,30,12\nSearch,24,10\nCart,32,15\nOrders,26,9\nSearch,30,14\nCart,27,8",
    context: 8, switchCost: 6, limit: 45,
    note: "brief", prep: 3, saved: 5, policy: "area"
  });
  const steps = [
    ["Swarm", "PR Review Lab", "Run the swarm",
      "A pull request (PR) asks someone to review a code change. When several coding agents work in parallel, can people keep up? Set up your team and try a batch."],
    ["Baseline", "Where does time go?", "Try a handoff",
      "Start with the oldest ready PR. Each reviewer has to learn why the change was made, then check the code. Switching to another part of the codebase can take extra time."],
    ["Handoff", "What should agents send?", "Choose review order",
      "A handoff is the note an agent sends with its code. Writing it takes time. Try a format and estimate how many minutes it saves the reviewer."],
    ["Review", "Who reviews what next?", "Compare results",
      "Each time someone is free, the team picks a PR from the queue. Change the rule and watch the same batch run again."],
    ["Compare", "Did the change help?", "Try another setup",
      "Compare the same PRs with one change at a time. Then pick a PR to see how it moved through the queue."]
  ];
  const notes = {
    none: ["Code only", "No extra preparation or context savings.", 0, 0],
    short: ["Short summary", "Explain the goal and the change.", 1, 2],
    brief: ["Review brief", "Add the decision, risk and test evidence.", 3, 5]
  };
  const policies = {
    oldest: ["Oldest first", "Take the PR that has waited longest."],
    area: ["Match by area", "Prefer a PR in the reviewer’s last code area."],
    short: ["Shortest check first", "Prefer the smallest estimated code check."]
  };
  let state = defaults(), step = 0, reached = 0, selected = null, report;
  const min = n => n + " min";
  const delta = (a, b) => a === b ? "at the same time" : min(Math.abs(a-b)) + (a > b ? " earlier" : " later");
  const sum = (rows, key) => rows.reduce((n, j) => n + j[key], 0);
  const range = (key, label, low, high, unit = " min") =>
    `<div class="adjust"><label for="${key}">${label}</label><output for="${key}">${state[key]}${unit}</output>
      <input id="${key}" data-unit="${unit}" type="range" min="${low}" max="${high}" value="${state[key]}"></div>`;
  const options = (name, label, choices) =>
    `<fieldset class="options"><legend>${label}</legend>${Object.entries(choices).map(([value, [title, copy]]) =>
      `<label class="choice"><input type="radio" name="${name}" value="${value}" ${state[name] === value ? "checked" : ""}>
        <span><b>${title}</b><small>${copy}</small></span></label>`).join("")}</fieldset>`;
  const people = () => range("agents", "Coding agents", 1, 24, "") + range("reviewers", "Human reviewers", 1, 12, "");
  const table = rows => `<dl>${rows.map(([key, value]) => `<div><dt>${key}</dt><dd>${value}</dd></div>`).join("")}</dl>`;
  const bars = (rows, key = "finish") => {
    const max = Math.max(1, ...rows.map(r => r[key]));
    return rows.map(row => `<div class="bar"><div>${row.label}<b>${min(row[key])}</b></div>
      <div class="track" aria-hidden="true"><div style="width:${row[key] / max * 100}%"></div></div></div>`).join("");
  };

  function controls() {
    switch (step) {
      case 0:
        return people() + `<label for="source">PR batch</label>
          <select id="source"><option value="example">Winni’s sample workload</option><option value="custom">Enter my own timings</option></select>
          ${state.source === "example" ? range("count", "Pull requests", 1, 100, "") + "<small>Fictional PRs take 24–48 minutes to code and 8–20 minutes to check.</small>" :
            `<label class="rows" for="rows">One PR per line</label><small id="format">Area, coding minutes, code check minutes. Use the same label for related PRs. Replace the example with up to 100 anonymous rows, without a header.</small>
            <textarea id="rows" spellcheck="false" maxlength="4000" aria-describedby="format hint"></textarea>`}`;
      case 1:
        return range("context", "Learn the context per PR", 0, 30) +
          range("switchCost", "Switch code areas", 0, 30) +
          `<details><summary>Try a different team size</summary>${people()}</details>`;
      case 2:
        return options("note", "Context handoff", notes) + (state.note === "none" ? "" :
          range("prep", "Agent time per note", 0, 20) + range("saved", "Reviewer time saved per PR", 0, state.context));
      case 3:
        return options("policy", "Review order", policies) + (state.policy === "oldest" ? "" :
          range("limit", "Give older PRs priority after", 0, 180) +
          `<small>Once the oldest PR reaches this wait, it goes next. A busy team can still exceed the threshold.</small>`);
      case 4:
        return `<div id="comparison"></div><button id="download">Download report ↓</button>
          <small>JSON includes the workload, assumptions and every review.</small>`;
    }
  }

  function experiment() {
    const jobs = state.source === "example" ? ReviewModel.example(state.count) : ReviewModel.parse(state.rows);
    const team = {agents: state.agents, reviewers: state.reviewers, context: state.context,
      switchCost: state.switchCost, limit: state.limit};
    const run = (label, note, policy) => {
      const handoff = {format: notes[note][0], prep: note === "none" ? 0 : state.prep, saved: note === "none" ? 0 : state.saved};
      return {label, handoff, policy, ...ReviewModel.simulate(jobs, team, handoff, policy)};
    };
    const baseline = run("Baseline", "none", "oldest");
    const handoff = run("Handoff only", state.note, "oldest");
    const routing = run("Review order only", "none", state.policy);
    const trial = run("Your setup", state.note, state.policy);
    return {model: "Winnilab PR Review Lab v1", units: "minutes", team, jobs, baseline, handoff, routing, trial};
  }

  function baselineView(base) {
    const worst = base.trace.find(j => j.wait === base.longest);
    return `<h2>Oldest first · code only</h2>
      <div class="total">${min(base.finish)} <small>until the last review ends</small></div>
      ${table([["90th percentile wait", min(base.p90)], ["Area switches", base.switches],
        ["Total reviewer time", min(base.active)]])}
      <p>${base.longest ? `<b>PR #${worst.id} waited longest.</b> It was ready at minute ${worst.ready}, but reviewer ${worst.reviewer} could only start at minute ${worst.start}.` :
        "<b>No queue formed.</b> A reviewer was free each time a PR arrived."}</p>
      <small>Wait starts when a PR is ready and ends when a human picks it up. At least 90% waited ${min(base.p90)} or less.</small>`;
  }

  function handoffView(base, handoff) {
    return `<h2>Example · Checkout</h2><div class="paper">
      <b>Prevent duplicate orders</b>
      ${state.note === "none" ? "<p>Only the code changes are attached. The reviewer reconstructs the intent.</p>" :
        "<p>Retrying a slow checkout could create a second order. We now reuse the original order key.</p>"}
      ${state.note === "brief" ? `<p><b>Decision</b> · Keep one key per purchase, even across retries.</p>
        <p><b>Risk</b> · Two different purchases must never share a key.</p>
        <p><b>Tests</b> · A retry produced one receipt. Two new purchases produced two.</p>` : ""}</div>
      <h2>Batch finish</h2>${bars([base, handoff])}
      <p>Agents spend ${min(state.prep * base.trace.length)} on notes in total. Each human still checks the code.</p>`;
  }

  function orderView(handoff, trial) {
    const j = trial.trace.slice().sort((a,b) => b.readyCount - a.readyCount || a.start - b.start)[0];
    return `<h2>Same handoff, new order</h2>
      ${bars([{...handoff, label:"Oldest first"}, {...trial, label:policies[state.policy][0]}])}
      ${table([["Area switches", handoff.switches + " → " + trial.switches],
        ["Longest wait", min(handoff.longest) + " → " + min(trial.longest)]])}
      <div class="paper"><b>Minute ${j.start} · ${j.readyCount} ready</b>
      <p>Reviewer ${j.reviewer} takes PR #${j.id} (${j.area}). ${j.reason}. ${switchText(j)}</p></div>
      <small>Finish times include coding, handoff, queue and human review. The shortest-check rule assumes accurate estimates.</small>`;
  }
  function switchText(j) {
    if (j.previousArea === null) return "First review, no switch.";
    if (j.previousArea === j.area) return "Same area, no switch.";
    return `Switching from ${j.previousArea} adds ${min(j.switching)}.`;
  }

  function compare({baseline: base, handoff, routing, trial, jobs}) {
    const runs = [base, handoff, routing, trial];
    const slower = trial.trace.filter((j, i) => j.wait > base.trace[i].wait).length;
    const visible = runs.filter((r, i) => i === 0 || i === 3 || (state.note !== "none" && state.policy !== "oldest"));
    $("comparison").innerHTML = `<h2>Batch finish</h2>${bars(visible)}
      <p><b>Your setup finishes ${delta(base.finish, trial.finish)}.</b>
      ${slower ? `${slower} of ${jobs.length} PRs waited longer for a reviewer.` : "No individual PR waited longer for a reviewer."}</p>
      <h3>Baseline → your setup</h3>${table([["90th percentile wait", min(base.p90) + " → " + min(trial.p90)],
        ["Longest wait", min(base.longest) + " → " + min(trial.longest)],
        ["Area switches", base.switches + " → " + trial.switches],
        ["Reviewer time", min(base.active) + " → " + min(trial.active)]])}
      <small>Reviewer time adds up everyone’s context, switching and code checks. It can exceed elapsed time.</small>`;
    if (selected === null) selected = trial.trace.reduce((a,b) => b.wait > a.wait ? b : a).id;
    $("preview").innerHTML = `<h2>Follow one PR</h2>
      <p>${notes[state.note][0]} · ${policies[state.policy][0]}</p>
      <label for="inspect">Pick a change</label>
      <select id="inspect">${trial.trace.map(j => `<option value="${j.id}">#${j.id} · ${j.area}</option>`).join("")}</select>
      <div id="story" aria-live="polite"></div>
      <details><summary>Try this with your team</summary>
      <p>Choose a small batch of similar changes. Time the agent’s preparation and the reviewer’s reading separately. Compare waits, requested fixes and defects after release before changing team policy.</p></details>
      <small>These are timing estimates. The simulation holds code checks constant and doesn’t predict defects or rework.</small>`;
    $("inspect").value = selected;
    $("inspect").onchange = () => {selected = +$("inspect").value; story();};
    story();
  }

  function story() {
    const a = report.baseline.trace[selected - 1], b = report.trial.trace[selected - 1];
    const line = (j, title) => {
      const parts = [j.coding, j.prep, j.wait, j.switching + j.context + j.review];
      return `<div class="lane"><b>${title} · ${min(j.done - j.assigned)}</b>
      <div aria-hidden="true">${parts.map(n => `<i style="flex:${n}"></i>`).join("")}</div>
      <small>${parts.join(" + ")} min</small></div>`;
    };
    $("story").innerHTML = `<p>Wait time · ${min(a.wait)} → ${min(b.wait)}</p><div class="key"><span>Code</span><span>Note</span><span>Wait</span><span>Review</span></div>
      ${line(a, "Baseline") + line(b, "Your setup")}
      <ol class="events">
      <li><b>Minute ${b.assigned}</b> · Agent ${b.agent} starts coding.</li>
      <li><b>Minute ${b.ready}</b> · PR #${b.id} joins the queue.</li>
      <li><b>Minute ${b.start}</b> · Reviewer ${b.reviewer} picks it up. ${b.reason}. ${switchText(b)}</li>
      <li><b>Minute ${b.done}</b> · Finished ${delta(a.done, b.done)} ${a.done === b.done ? "as" : "than"} baseline.</li></ol>
      <small>Human review includes ${min(b.switching)} switching, ${min(b.context)} learning context and ${min(b.review)} checking code.</small>`;
    const scale = Math.max(a.done - a.assigned, b.done - b.assigned);
    $("story").querySelectorAll(".lane div").forEach((el, i) => {
      const j = i ? b : a;
      el.style.width = ((j.done - j.assigned) / scale * 100) + "%";
    });
  }

  function update() {
    $("hint").textContent = "";
    $("next").disabled = false;
    try {
      report = experiment();
    } catch (error) {
      if (step !== 0 || state.source !== "custom") throw error;
      $("hint").textContent = error.message;
      $("next").disabled = true;
      $("preview").textContent = "Enter valid rows to see your batch.";
      return;
    }
    const {jobs, baseline, handoff, trial} = report;
    switch (step) {
      case 0:
        $("preview").innerHTML = `<h2>${jobs.length} PRs · ${new Set(jobs.map(j => j.area)).size} code areas</h2>
          <p>Each free agent takes the next task. Once it’s ready, one human reviews it.</p>
          <small>${sum(jobs, "coding")} coding minutes and ${sum(jobs, "review")} minutes of code checks, split across the team.</small>`;
        break;
      case 1:
        $("preview").innerHTML = baselineView(baseline);
        $("hint").textContent = "Try adding a reviewer. Does the queue shrink? Keep the team size you want for the comparison.";
        break;
      case 2:
        $("preview").innerHTML = handoffView(baseline, handoff);
        break;
      case 3:
        $("preview").innerHTML = orderView(handoff, trial);
        break;
      case 4:
        compare(report);
        break;
    }
  }

  function download() {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], {type:"application/json"}));
    link.download = "winnilab-pr-review.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  }

  function render() {
    const [label, title, action, intro] = steps[step];
    $("lesson").dataset.step = step;
    $("counter").textContent = `Step ${step+1} of ${steps.length}`;
    $("path").innerHTML = steps.map(([name], i) =>
      `<button aria-label="${i+1}. ${name}" ${step === i ? 'aria-current="step"' : ""} ${i > reached || step === i ? "disabled" : ""}>
        <span>${i < step ? "✓" : i+1}</span>${name}</button>`).join("");
    Array.from($("path").children).forEach((button, i) => button.onclick = () => {
      if (!$("next").disabled) go(i);
      else $("rows").focus();
    });
    $("kicker").textContent = step ? "PR Review Lab · " + label : "";
    $("title").textContent = title;
    $("instructions").innerHTML = `<p>${intro}</p>`;
    $("shop").hidden = step !== 0;
    $("controls").innerHTML = controls();
    if ($("source")) $("source").value = state.source;
    if ($("rows")) $("rows").value = state.rows;
    if ($("download")) $("download").onclick = download;
    $("back").hidden = !step;
    $("next").textContent = action;
    $("save-note").textContent = step === 0 ? "Runs in this tab. No account or repository access needed." :
      step === 4 ? "Download your results before leaving this page." : "Change any setting to replay the same workload.";
    update();
  }

  function go(next) {
    step = next;
    reached = Math.max(reached, step);
    selected = null;
    render();
    $("title").focus({preventScroll:true});
    document.querySelector(".topline").scrollIntoView({block:"start"});
  }

  $("controls").oninput = ({target}) => {
    if (target.type === "range") {
      state[target.id] = target.valueAsNumber;
      target.previousElementSibling.value = target.value + target.dataset.unit;
      if (target.id === "context") state.saved = Math.min(state.saved, state.context);
    } else if (target.id === "rows") state.rows = target.value;
    else return;
    update();
  };
  $("controls").onchange = ({target}) => {
    if (target.type !== "radio" && target.id !== "source") return;
    const key = target.name || target.id;
    state[key] = target.value;
    if (key === "note") {
      state.prep = notes[state.note][2];
      state.saved = Math.min(notes[state.note][3], state.context);
    }
    render();
    (key === "source" ? $("source") : document.querySelector("input:checked")).focus({preventScroll:true});
  };
  $("back").onclick = () => go(step - 1);
  $("next").onclick = () => go((step + 1) % steps.length);
  $("restart").onclick = () => $("confirm").showModal();
  $("confirm").onclose = () => {
    if ($("confirm").returnValue === "yes") {
      $("confirm").returnValue = "";
      state = defaults();
      reached = 0;
      go(0);
    }
  };
  render();
})();
