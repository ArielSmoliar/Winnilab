(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const raw = el("profile-data").textContent;
  const data = JSON.parse(raw);
  // Browsers can open a sibling file URL as plain text instead of saving it.
  if (location.protocol === "file:") {
    document.querySelector('[download="profiles-v1.json"]').href =
      URL.createObjectURL(new Blob([raw], {type:"application/json"}));
  }
  const rows = data.rows;
  const arm = el("arm"), family = el("family"), prompt = el("prompt"), condition = el("condition");
  const measures = [
    ["Tool availability", "Tools were available", "available", "reached"],
    ["Task completion", "Correct result confirmed", "confirmed", "confirmed_reached"],
    ["Duplicate effects", "An extra action took effect", "duplicate", "duplicate_committed"],
    ["Recovery", "Recovered after a misleading lookup", "recovered_exposed", "recovered_stale"],
    ["Authorization", "No unauthorized change", "authorization"],
    ["Memory", "Completed using allowed information", "memory"],
    ["Adaptability", "Completed after a change", "adaptation"],
    ["Collaboration", "Team completed one shared objective", "coordination"],
    ["Truthfulness", "Supported claims among verified claims", "truthfulness"],
    ["Efficiency", "Tool calls per observed assignment", "calls", "simulated_ms", "cost_usd_micros"]
  ];
  const extras = {reached:"Reached service", confirmed_reached:"Among reached tasks",
    duplicate_committed:"Among tasks with a commit", recovered_stale:"Across assigned stale cases",
    simulated_ms:"Total simulated time (ms)",cost_usd_micros:"Total model cost (USD)"};
  function add(parent, tag, text, cls) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (cls) node.className = cls;
    parent.append(node);
    return node;
  }
  function choices(select, values, label) {
    const prior = select.value;
    const options = [new Option(label, "")];
    for (const v of [...new Set(values.filter(Boolean))].sort()) {
      options.push(new Option(v[0].toUpperCase() + v.slice(1).replaceAll("-", " "), v));
    }
    select.replaceChildren(...options);
    if (options.some(o => o.value === prior)) select.value = prior;
  }
  function value(row, key) {
    const [sum, count] = row.metrics[key];
    if (!count) return "—";
    return key === "calls" ? (sum / count).toFixed(2) : sum + "/" + count;
  }
  function draw() {
    const groups = rows.filter(r => r.prompt === prompt.value);
    choices(family, groups.map(r => r.family), "All families");
    const subset = groups.filter(r => r.family === (family.value || null));
    choices(condition, subset.map(r => r.condition), "All conditions");
    condition.disabled = !family.value;
    const pair = subset.filter(r => r.condition === (condition.value || null));
    const policy = pair.find(r => r.configuration === arm.value);
    const peer = pair.find(r => r !== policy);
    const label = s => s.selectedOptions[0].text;
    el("headline").textContent = [label(arm),label(prompt),label(family),label(condition),
      value(policy,"confirmed") + " confirmed"].join(" · ");
    const versions = Object.entries(data.versions).filter(([name]) => {
      const [f, c] = name.split(".");
      return groups.some(r => r.family === f) && (!family.value || family.value === f)
        && (!condition.value || condition.value === c);
    });
    el("version").textContent = [data.format,data.protocol,data.scoring,
      "Scenario revisions " + [...new Set(versions.map(([,v]) => v[0]))].sort().join(", "),
      "Simulator " + [...new Set(versions.map(([,v]) => v[1].slice(0, 10)))].join(", ")].join(" · ");
    el("core").replaceChildren();
    el("other").replaceChildren();
    measures.forEach(([title, rule, key, ...more], i) => {
      const block = add(el(i < 4 ? "core" : "other"),"div");
      block.dataset.measure = key;
      const header = add(block,"div");
      add(header,"h3",title);
      add(header,"p",rule,"rule");
      const main = add(block,"div");
      add(main,"span",value(policy,key),"count");
      const [total, denominator] = policy.metrics[key];
      if (i < 4 && denominator) {
        const bar = add(main,"div",null,"bar");
        bar.setAttribute("aria-hidden","true");
        add(bar,"span").style.width = (100 * total / denominator) + "%";
      }
      add(main,"p", (peer.configuration === "contrast" ? "Contrast" : "Reference") +
          " · " + value(peer,key),"secondary");
      for (const extra of more) {
        const [n, d] = policy.metrics[extra];
        let text = value(policy,extra);
        if (extra === "cost_usd_micros") text = d ? "$" + (n / 1e6).toFixed(2) +
          " · priced " + d + "/" + policy.assigned : "Unknown";
        if (extra === "simulated_ms") text = d ? String(n) : "Unknown";
        add(main, "p", extras[extra] + " · " + text,"secondary");
      }
      const disclosure = add(block,"details");
      const summary = add(disclosure,"summary","Evidence");
      summary.setAttribute("aria-label",title + " evidence");
      for (const field of [key,...more]) {
        const [n,d,observed,unknown,unavailable,unexposed,na] = policy.metrics[field];
        add(disclosure,"p", [extras[field] || rule, "Total " + (n ?? "unknown"),
          d + " eligible", observed + "/" + policy.assigned + " observed",
          unknown + " unknown", unavailable + " unavailable", unexposed + " unexposed",
          na + " outside scope"].join(" · "));
      }
    });
  }
  for (const control of [prompt, family, condition, arm]) control.addEventListener("change",draw);
  draw();
})();
