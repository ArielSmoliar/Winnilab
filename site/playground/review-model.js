// Independent coding tasks, then a shared, non-preemptive human review queue.
const ReviewModel = (() => {
  const areas = ["Checkout", "Search", "Catalog", "Orders"];
  const rotation = [0, 2, 1, 3, 0, 3, 2, 1, 2, 0, 3, 1];

  function example(count) {
    return Array.from({length: count}, (_, i) => ({
      area: areas[rotation[i % rotation.length]],
      coding: 24 + (i * 17 + 5) % 25,
      review: 8 + (i * 7 + 4) % 13
    }));
  }

  function parse(text) {
    const rows = text.trim().split(/\r?\n/);
    if (rows.length > 100) throw Error("Use at most 100 PRs.");
    return rows.map((row, i) => {
      const fields = row.split(",").map(s => s.trim());
      const [area, coding, review] = fields;
      if (fields.length !== 3 || !/^[a-zA-Z0-9][a-zA-Z0-9 _-]{0,23}$/.test(area)
          || ![coding, review].every(v => /^\d{1,4}$/.test(v) && +v >= 1 && +v <= 1440)) {
        throw Error("Check row " + (i + 1) + ". Use a short area name and two whole numbers from 1 to 1440. For example, Cart,30,12");
      }
      return {area, coding: +coding, review: +review};
    });
  }

  function simulate(jobs, team, handoff, policy) {
    const agents = Array(team.agents).fill(0);
    const reviewers = Array.from({length: team.reviewers}, (_, i) => ({
      id: i + 1, free: 0, area: null
    }));
    const queue = jobs.map((job, index) => {
      const assigned = Math.min(...agents);
      const agent = agents.indexOf(assigned);
      const ready = assigned + job.coding + handoff.prep;
      agents[agent] = ready;
      return {...job, id: index + 1, agent: agent + 1, assigned, ready};
    }).sort((a, b) => a.ready - b.ready || a.id - b.id);

    const trace = [];
    let switches = 0, active = 0;
    while (queue.length) {
      const start = Math.max(queue[0].ready, Math.min(...reviewers.map(r => r.free)));
      const idle = reviewers.filter(r => r.free <= start).sort((a, b) => a.free - b.free);
      const waiting = queue.filter(j => j.ready <= start);
      const oldest = waiting[0];
      let job = oldest, reason = "Oldest ready PR";
      if (policy !== "oldest" && start - oldest.ready >= team.limit) {
        reason = "Oldest PR reached the priority threshold";
      } else if (policy === "area") {
        const match = waiting.find(j => idle.some(r => r.area === j.area));
        if (match) {
          job = match;
          reason = "Matches a free reviewer’s last area";
        }
      } else if (policy === "short") {
        job = waiting.reduce((a, b) => a.review <= b.review ? a : b);
        reason = "Shortest estimated code check";
      }
      const person = (policy === "area" && idle.find(r => r.area === job.area)) || idle[0];
      const changed = person.area !== null && person.area !== job.area;
      const switching = changed ? team.switchCost : 0;
      const context = team.context - handoff.saved;
      const done = start + switching + context + job.review;
      trace.push({...job, prep: handoff.prep, start, wait: start - job.ready,
        reviewer: person.id, previousArea: person.area, switching, context, done,
        readyCount: waiting.length, reason});
      switches += Number(changed);
      active += done - start;
      person.free = done;
      person.area = job.area;
      queue.splice(queue.indexOf(job), 1);
    }
    const waits = trace.map(j => j.wait).sort((a, b) => a - b);
    return {
      finish: Math.max(...reviewers.map(r => r.free)), active, switches,
      p90: waits[Math.ceil(waits.length * 0.9) - 1], longest: waits.at(-1),
      trace: trace.sort((a, b) => a.id - b.id)
    };
  }

  return {example, parse, simulate};
})();
