(() => {
  const byId = id => document.getElementById(id);
  const {types, runs} = JSON.parse(byId("support-data").textContent);
  const form = byId("settings");
  const group = byId("group");
  const publicURL = document.querySelector('meta[property="og:url"]').content;
  let shareURL;
  const fields = ["load", "general", "specialist", "threshold"];
  const modes = ["People only", "AI drafts", "AI first"];
  const roles = ["Staff handle every request", "Staff check each draft", "AI handles routine work"];
  const notes = {
    ordinary: "Requests arrive at their usual times.",
    peak: "Requests arrive two minutes apart each day.",
    outage: "Staff start 100 minutes late each day. AI is still available."
  };
  const metrics = {
    resolved: "Resolved",
    alone: "Resolved by AI alone",
    left: "Left before help",
    late: "Late or missing reply",
    wait: "Longest wait (min)",
    minutes: "Staff time (min)"
  };
  const reasons = {
    "durable-resolution": "too few resolved",
    "quality-drop": "too far below people only",
    wait_minutes: "long wait",
    queue_depth: "long queue",
    critical_errors: "critical error"
  };
  function element(tag, text) {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
  }
  for (const [key, type] of Object.entries(types)) {
    group.add(new Option(type.label + " (" + type.count + ")", key));
  }

  function settings() {
    return fields.map(key => form.elements[key].value);
  }
  function displayTime(minutes) {
    return Math.floor(minutes / 60) + "h " + minutes % 60 + "m";
  }
  function bar({total}, index) {
    const row = element("div", "");
    const label = element("strong", modes[index]);
    label.append(element("small", roles[index]));
    const track = element("div", "");
    track.className = "track";
    track.setAttribute("aria-hidden", "true");
    const fill = element("div", "");
    fill.style.width = total.resolved + "%";
    track.append(fill);
    row.append(label, track, element("b", total.resolved));
    return row;
  }
  function comparison(rows) {
    const people = rows[0].total;
    const first = rows[2].total;
    const delta = first.resolved - people.resolved;
    const change = delta ? "resolved " + Math.abs(delta) + (delta > 0 ? " more" : " fewer")
      + (Math.abs(delta) === 1 ? " request" : " requests") + " than staff working alone"
      : "resolved as many requests as staff working alone";
    const left = first.left === 0 ? "Nobody left before getting help."
      : first.left + (first.left === 1 ? " customer" : " customers") + " left before getting help.";
    return "The AI-first team " + change + ". AI resolved " + first.alone + " on its own. " + left;
  }
  function table(rows) {
    const type = types[group.value];
    const selected = type ? [group.value] : Object.keys(types);
    const values = rows.map(row => type ? row.groups[group.value] : row.total);
    byId("description").textContent = type
      ? type.count + " requests. The team has " + type.reply + " minutes to reply and "
        + type.deadline / 60 + " hours to resolve each one."
      : "Count every request, including customers who left. Staff time covers the whole team.";
    byId("details").replaceChildren(...Object.entries(metrics).map(([key, title]) => {
      const tr = document.createElement("tr");
      const heading = element("th", key === "minutes" ? "Staff time" : title);
      heading.scope = "row";
      tr.append(heading, ...values.map(row => element("td", key === "minutes" ? displayTime(row[key]) : row[key])));
      return tr;
    }));
    const checks = byId("checks");
    checks.replaceChildren();
    const misses = [0, 0, 0];
    for (const key of selected) {
      const limits = types[key].limits;
      checks.append(element("h3", types[key].label), element("p",
        "Resolve at least " + limits.min_durable_percent + "%. Keep waits to "
        + limits.max_wait_minutes + " minutes or less and queues to "
        + limits.max_queue_depth + " or fewer. Allow no critical errors and at most a "
        + limits.max_drop_points + " percentage point drop from people only."));
      rows.forEach((row, i) => {
        const flags = row.groups[key].misses;
        if (flags.length) misses[i]++;
        const line = element("div", "");
        line.append(element("strong", modes[i]), " · ",
          flags.length ? flags.map(flag => reasons[flag]).join(", ") : "within limits");
        checks.append(line);
      });
    }
    checks.parentElement.querySelector("summary").textContent = type
      ? "Service targets missed by " + misses.reduce((a, b) => a + b) + " of 3 teams"
      : "Check service targets · AI first missed targets in " + misses[2] + " of 5 request types";
  }
  function render() {
    const key = settings().join("-");
    const rows = runs[key];
    byId("load-note").textContent = notes[form.elements.load.value];
    byId("quick").replaceChildren(element("strong", "Resolved out of 100"), ...rows.map((row, i) => {
      const item = element("span", modes[i]);
      item.append(element("b", row.total.resolved));
      return item;
    }));
    byId("bars").replaceChildren(...rows.map(bar));
    byId("finding").textContent = comparison(rows);
    table(rows);
    byId("fallback").hidden = true;
    byId("notice").textContent = "";
    const hash = key + (group.value === "all" ? "" : "/" + group.value);
    shareURL = publicURL + "#" + hash;
    if (location.hash.slice(1) !== hash) history.replaceState(null, "", "#" + hash);
  }
  function restore() {
    const [key, condition] = location.hash.slice(1).split("/");
    if (Object.hasOwn(runs, key)) {
      const values = key.split("-");
      fields.forEach((name, i) => { form.elements[name].value = values[i]; });
      group.value = Object.hasOwn(types, condition) ? condition : "all";
    } else {
      form.reset();
    }
    render();
  }
  form.addEventListener("change", render);
  group.addEventListener("change", render);
  form.addEventListener("reset", () => {
    group.value = "all";
    // The browser restores default input values after the reset event.
    setTimeout(render, 0);
  });
  window.addEventListener("hashchange", restore);

  // The fragment stores the setup, so move focus without navigating to #main.
  document.querySelector('a.skip[href="#main"]').addEventListener("click", event => {
    event.preventDefault();
    const main = byId("main");
    main.tabIndex = -1;
    main.focus();
    main.scrollIntoView();
  });

  byId("copy").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(shareURL);
      byId("notice").textContent = "Link copied.";
    } catch {
      const fallback = byId("fallback");
      fallback.hidden = false;
      const input = fallback.querySelector("input");
      input.value = shareURL;
      input.select();
    }
  });
  byId("download").addEventListener("click", () => {
    const values = settings();
    const key = values.join("-");
    const csv = [["Simulation", "Load", "Generalists", "Specialists", "AI threshold",
      "Team", "Request type", "Assigned", ...Object.values(metrics), "Missed limits"]];
    runs[key].forEach((row, i) => {
      const prefix = ["Fictional support", ...values, modes[i]];
      for (const [id, data] of Object.entries({all: row.total, ...row.groups})) {
        csv.push([...prefix, types[id]?.label || "All", types[id]?.count || 100,
          ...Object.keys(metrics).map(name => data[name]),
          data.misses?.map(flag => reasons[flag]).join(" / ") || (id === "all" ? "See types" : "None")]);
      }
    });
    const file = new Blob([csv.map(row => row.join(",")).join("\r\n")], {type: "text/csv"});
    const link = document.createElement("a");
    link.href = URL.createObjectURL(file);
    link.download = "fictional-support-" + key + ".csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    byId("notice").textContent = "Saved all five request types.";
  });
  restore();
  byId("desk").hidden = false;
})();
