// Discrete events in simulated time. No prompts, tools or generated code run here.
const Workflow = (() => {
  "use strict";
  const roles = {agent:"Agent", human:"Person", delay:"Wait"};
  const units = {sec:"seconds", min:"minutes", hr:"hours", day:"days"};
  const faults = {none:"Everything works", lost:"Action succeeds, reply gets lost",
    outage:"Action fails before it takes effect", slow:"Action takes longer"};
  const policies = {retry:"Try again", check:"Check the record first", stop:"Pause for help"};
  const oneOf = (obj, key) => typeof key === "string" && Object.hasOwn(obj, key);
  const integer = (n, min=1, max=86400) => Number.isInteger(n) && n >= min && n <= max;
  function validate(c) {
    if (!c || !Array.isArray(c.steps) || !integer(c.steps.length, 1, 12)) throw Error("Use 1 to 12 steps.");
    if (!integer(c.count,1,100) || !integer(c.agents,1,24) || !integer(c.people,1,24))
      throw Error("Use 1–100 items and 1–24 workers of each kind.");
    if (!oneOf(units,c.unit) || !oneOf(faults,c.fault) || !oneOf(policies,c.policy))
      throw Error("Choose a time unit, a disruption and a response.");
    if (!integer(c.gap,0) || !integer(c.deadline,0) || !integer(c.wait) ||
        !integer(c.at,0,c.steps.length-1) || !integer(c.every,1,100))
      throw Error("Check your timing, affected step and frequency.");
    for (const s of c.steps) {
      if (!s || typeof s.name !== "string" || !s.name.trim() || s.name.length > 120 ||
          !oneOf(roles,s.role) || !integer(s.duration) || !integer(s.each,1,100))
        throw Error("Give every step a name, a worker, a duration and a frequency.");
    }
    if (!c.steps.some(s=>s.each===1)) throw Error("Set at least one step’s frequency to 1 so every item has work to do.");
    return c;
  }

  // Project onto the editable fields. Reports may include traces, but imports
  // only accept a plan. Always recompute results from the validated data.
  function copy(c) {
    validate(c);
    const {unit,count,agents,people,gap,deadline,fault,at,every,wait,policy} = c;
    return {unit,count,agents,people,gap,deadline,fault,at,every,wait,policy,
      steps:c.steps.map(({name,role,duration,each})=>({name,role,duration,each}))};
  }

  function run(input) {
    const plan = copy(input);
    const {steps,agents,people,count,gap,deadline,fault,at,every,wait,policy} = plan;
    const pools = {agent:Array(agents).fill(0), human:Array(people).fill(0)};
    const events = [], pending = [];
    const totals = steps.map(()=>({busy:0,queued:0,visits:0}));
    const items = Array.from({length:count}, (_,i)=>({
      id:i+1, arrival:i*gap, queued:0, duplicates:0, status:"open", records:[]
    }));
    function log(job,time,kind,text,step=null) {
      events.push({item:job.id,time,kind,step,text});
    }
    function schedule(job,time,index,phase="work") {
      pending.push({job,time,index,phase});
    }
    for (const job of items) schedule(job,job.arrival,0);
    let affected = 0;
    // Each pending item is a request for the next available worker. Stable
    // ordering resolves equal-time requests in the order they entered the queue.
    while (pending.length) {
      pending.sort((a,b)=>a.time-b.time);
      const {job,time,index,phase} = pending.shift();
      if (index===0 && phase==="work") log(job,time,"arrival","Work arrives.");
      if (index===steps.length) {
        job.end = time;
        job.status = job.duplicates ? "duplicate" : "done";
        log(job,time,job.status,job.duplicates ? "Finished with a repeated action." : "Finished once.");
        continue;
      }
      const s = steps[index];
      if (phase==="work" && job.id % s.each) {
        log(job,time,"skip",`Skipped “${s.name}” for this item.`,index);
        schedule(job,time,index+1);
        continue;
      }
      const checking = phase==="check";
      const role = checking ? "agent" : s.role;
      const pool = pools[role];
      const slot = pool ? pool.indexOf(Math.min(...pool)) : -1;
      const start = pool ? Math.max(time,pool[slot]) : time;
      const hit = index===at && phase==="work" && fault!=="none" && job.id % every===0;
      if (hit) affected++;
      const duration = checking ? 1 : s.duration + (hit && fault==="slow" ? wait : 0);
      const end = start + duration;
      if (pool) pool[slot]=end;
      job.queued += start-time;
      totals[index].queued += start-time;
      totals[index].busy += duration;
      totals[index].visits++;
      const worker = pool ? roles[role]+" "+(slot+1) : "Timer";
      if (start>time) log(job,time,"queue",`Wait ${start-time} ${plan.unit} for ${worker.toLowerCase()}.`,index);
      const action = checking ? "Look up the previous result" : s.name;
      log(job,start,"start",`${worker} · ${phase==="again"?"Try again · ":""}${action}`,index);
      if (checking) {
        const found = job.records.includes(index);
        log(job,end,"check",found ? "Record found. No need to repeat the action." : "No record. Try once more.",index);
        if (found) schedule(job,end,index+1);
        else schedule(job,end,index,"again");
        continue;
      }
      if (hit && fault==="slow") log(job,start,"slow",`Extra delay of ${wait} ${plan.unit}.`,index);
      if (!(hit && fault==="outage")) {
        const repeated=job.records.includes(index);
        job.records.push(index);
        if (repeated) job.duplicates++;
        log(job,end,repeated?"repeat":"effect",`${s.name} · ${repeated?"recorded twice":"complete"}.`,index);
      }
      if (hit && (fault==="lost" || fault==="outage")) {
        log(job,end,"fault",fault==="lost" ? "The action happened, but the worker got no reply." : "No reply. The action never happened.",index);
        if (policy==="stop") {
          job.status="paused";
          job.end=end+wait;
          log(job,job.end,"paused","Still no reply. Paused for help.",index);
        } else {
          log(job,end,"wait",`Allow ${wait} ${plan.unit} for a reply.`,index);
          schedule(job,end+wait,index,policy==="check"?"check":"again");
        }
      } else schedule(job,end,index+1);
    }
    events.sort((a,b)=>a.time-b.time);
    const elapsed = Math.max(...items.map(j=>j.end));
    const paused = items.filter(j=>j.status==="paused").length;
    const duplicates = items.filter(j=>j.duplicates).length;
    const late = deadline ? items.filter(j=>j.status!=="paused" && j.end-j.arrival>deadline).length : 0;
    const passed = items.filter(j=>j.status==="done" && (!deadline || j.end-j.arrival<=deadline)).length;
    const queued = items.reduce((sum,j)=>sum+j.queued,0);
    return {plan,items,events,totals,stats:{elapsed,passed,paused,duplicates,late,queued,affected}};
  }
  return {roles,units,faults,policies,copy,run};
})();
