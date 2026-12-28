// One eight-hour queue. All times are whole minutes from opening.
const Production = (() => {
  "use strict";
  const close = 480, header = "shift,minute,work,wait,people";
  const fields = {
    goal:["Minutes to finish a request",1,480,30],
    target:["Requests meeting that goal (%)",1,100,90],
    share:["Requests sent to AI first (%)",0,100,50],
    agents:["AI agents working at once",1,10000,2],
    duration:["Minutes per AI attempt",1,120,3],
    handoff:["AI attempts needing a person (%)",0,100,30],
    staff:["People on the proposed shift",1,1000,4],
    wage:["Cost per person per hour ($)",0,10000,30,0.01],
    price:["Cost per AI attempt ($)",0,10000,0.10,0.01],
    hosting:["Cost per agent per shift ($)",0,10000,4,0.01],
    volume:["Extra requests (%)",0,100,30],
    trouble:["AI handoffs under pressure (%)",0,100,60]
  };
  const defaults = () => Object.fromEntries(Object.entries(fields).map(([k,f]) => [k,f[3]]));
  function parse(text) {
    const lines = text.trim().split(/\r?\n/);
    if (lines[0] !== header) throw Error("Use the five headings in the example, in order. Remove any extra columns.");
    if (lines.length > 10001) throw Error("Use at most 5,000 requests per shift.");
    const shifts = [[],[]];
    let team;
    lines.slice(1).forEach((line,i) => {
      const row = line.split(",").map(cell => cell.trim());
      const fail = msg => {throw Error("Row "+(i+2)+" — "+msg);};
      if (row.length !== 5 || row.some(v => !/^\d{1,6}$/.test(v)))
        fail("Use five whole numbers with no empty fields. Keep names and notes out of the file.");
      const [shift,at,work,wait,people] = row.map(Number);
      if (![1,2].includes(shift)) fail("Use 1 for the earlier shift or 2 for the later one.");
      if (at >= close || work < 1 || work > close || wait > 1440)
        fail("Use minute 0–479, work 1–480 and wait 0–1,440.");
      if (people < 1 || people > 1000 || (team !== undefined && people !== team))
        fail("Choose two shifts with the same team size, from 1 to 1,000 people.");
      team = people;
      shifts[shift-1].push({at,work,wait});
    });
    for (const [i,rows] of shifts.entries()) {
      if (rows.length < 20 || rows.length > 5000) throw Error("Shift "+(i+1)+" needs 20 to 5,000 completed requests. Include every arrival.");
      rows.sort((a,b) => a.at-b.at);
      // Two events at the same minute can release and reuse one seat.
      const changes = new Map();
      for (const {at,work,wait} of rows) {
        for (const [time,delta] of [[at+wait,1],[at+wait+work,-1]])
          changes.set(time,(changes.get(time)||0)+delta);
      }
      let busy = 0;
      for (const time of [...changes.keys()].sort((a,b)=>a-b)) {
        busy += changes.get(time);
        if (busy > team) throw Error("Shift "+(i+1)+" has more simultaneous tasks than people. Check minutes and team size.");
      }
    }
    if (JSON.stringify(shifts[0]) === JSON.stringify(shifts[1]))
      throw Error("These shifts look identical. Choose a separate later shift to check your replay.");
    return {early:shifts[0],later:shifts[1],team};
  }

  // A min-heap of next free times per worker. Separate queues for AI and people.
  function pool(count) {
    const free = Array(count).fill(0);
    return (ready,duration) => {
      const start = Math.max(ready,free[0]);
      free[0] = start+duration;
      let i = 0;
      while (2*i+1 < count) {
        let child = 2*i+1;
        if (child+1 < count && free[child+1] < free[child]) child++;
        if (free[child] >= free[i]) break;
        [free[i],free[child]] = [free[child],free[i]];
        i = child;
      }
      return start;
    };
  }
  function sample(slow=false) {
    const lines = [header];
    for (const shift of [1,2]) {
      const person = pool(4);
      for (let i=0; i<120; i++) {
        const at = Math.floor(i/30)*120 + Math.floor((i%30)*(shift===1?2.2:2));
        const work = [10,12,14,12,12][i%5] + (shift===2 ? (slow?6:Number(i%5===1)) : 0);
        lines.push([shift,at,work,person(at,work)-at,4].join(","));
      }
    }
    return lines.join("\n")+"\n";
  }
  const mean = rows => rows.reduce((s,r)=>s+r.work,0)/rows.length;
  function stats(rows,x,staff,attempts=0,returns=0) {
    const times = rows.map(r=>r.end-r.at).sort((a,b)=>a-b);
    const met = times.filter(t=>t<=x.goal).length;
    const overtime = rows.reduce((sum,r)=>sum+(r.human ? Math.max(0,r.end-Math.max(close,r.start)) : 0),0);
    const labor = Math.round((staff*close+overtime)*Math.round(100*x.wage)/60);
    const ai = attempts ? x.agents*Math.round(x.hosting*100)+attempts*Math.round(x.price*100) : 0;
    return {rows,met,total:rows.length,rate:100*met/rows.length,p95:times[Math.ceil(times.length*.95)-1],
      overtime,labor,ai,cents:labor+ai,attempts,returns,staff};
  }
  // Use only earlier handling times. Later arrivals are known inputs.
  function replay(data,x,assisted=false,extra=0,handoff=x.handoff) {
    const staff = assisted ? x.staff : data.team;
    const person = pool(staff), agent = pool(x.agents);
    const rows = [], human = [];
    let attempts=0, returns=0;
    const due = (i,p) => Math.round((i+1)*p/100)>Math.round(i*p/100);
    for (const [i,{at}] of data.later.entries()) {
      for (let j=0; j<1+Number(due(i,extra)); j++) {
        const r = {at,ready:at,work:data.early[rows.length%data.early.length].work,human:true};
        if (assisted && due(rows.length,x.share)) {
          r.aiStart = agent(at,x.duration);
          r.ready = r.aiStart+x.duration;
          if (due(attempts++,handoff)) returns++;
          else {r.human=false; r.end=r.ready;}
        }
        rows.push(r);
        if (r.human) human.push(r);
      }
    }
    human.sort((a,b)=>a.ready-b.ready);
    for (const r of human) {
      r.start = person(r.ready,r.work);
      r.end = r.start+r.work;
    }
    return stats(rows,x,staff,attempts,returns);
  }
  function compare(data,x) {
    const base = replay(data,x);
    const actual = stats(data.later.map(r=>({...r,human:true,start:r.at+r.wait,end:r.at+r.wait+r.work})),x,data.team);
    const work = mean(base.rows), observed = mean(data.later);
    const checks = [
      ["Average work",work,observed," min",Math.abs(observed-work)<=work*.1],
      ["95th percentile",base.p95,actual.p95," min",Math.abs(base.p95-actual.p95)<=5],
      ["Within "+x.goal+" min",base.rate,actual.rate,"%",Math.abs(base.met-actual.met)*100<=5*actual.total]
    ];
    const plan = replay(data,x,true);
    const stress = [[0,x.handoff],[x.volume,x.handoff],[0,x.trouble],[x.volume,x.trouble]]
      .map(([extra,handoff],i)=>({name:["Normal","More requests","Changed handoffs","Both changes"][i],
        result:i===0?plan:replay(data,x,true,extra,handoff)}));
    return {base,actual,checks,match:checks.every(c=>c[4]),plan,stress};
  }
  return {sample,parse,defaults,fields,replay,compare};
})();
