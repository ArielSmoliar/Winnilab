// A discrete-event scheduler. One queue entry per ready task, one slot per
// agent. The five time records per case support random access without a DOM log.
function createSwarmModel() {
  "use strict";
  const missions = {
    support:{name:"Customer support", goal:"Prepare a reply for each customer asking for a refund.",
      tasks:["Find the order","Check the receipt","Apply refund rules"], times:[3,5,2],
      update:"The return window changes from 30 days to 14.", old:"30 days", current:"14 days"},
    invoices:{name:"Invoice reconciliation",goal:"Match each supplier invoice to the order and route it for approval.",
      tasks:["Read the invoice","Match the purchase order","Find the approver"],times:[4,8,3],
      update:"Approvals move from Finance West to Finance East.", old:"Finance West",current:"Finance East"},
    rollout:{name:"IT rollout",goal:"Prepare an upgrade plan for each device across a company.",
      tasks:["Check disk space","Check compatibility","Pick a release"],times:[3,7,4],
      update:"The approved software release changes from v2 to v3.",old:"v2",current:"v3"},
    delivery:{name:"Order fulfillment",goal:"Prepare a shipping plan for every order in a warehouse network.",
      tasks:["Check inventory","Verify the address","Choose a warehouse"],times:[5,3,6],
      update:"New shipments switch from the North hub to the South hub.",old:"North hub",current:"South hub"}
  };
  const sizes = {
    small:{agents:4, leads:1, cases:6, rate:0, change:5, deadline:28},
    team:{agents:100, leads:10, cases:600, rate:10, change:35, deadline:90},
    enterprise:{agents:3000, leads:300, cases:30000, rate:200, change:60, deadline:90},
    large:{agents:10000, leads:1000, cases:100000, rate:800, change:60, deadline:90}
  };
  const modes={
    routing:{specialist:"Dedicated teams", pooled:"Shared task queue"},
    order:{parallel:"In parallel", serial:"One at a time"},
    memory:{copy:"Private copies",shared:"Shared record"}
  };
  function defaults(mission="support",size="small") {
    return {mission,...sizes[size],times:[...missions[mission].times],routing:"specialist",order:"parallel",memory:"copy"};
  }
  function check(c) {
    const valid=(v,min,max)=>Number.isInteger(v)&&v>=min&&v<=max;
    if (!c || !Object.hasOwn(missions,c.mission) || !valid(c.agents,4,10000) ||
        !valid(c.leads,1,c.agents-3) || !valid(c.cases,1,100000) ||
        !valid(c.rate,0,100000) || !valid(c.change,0,10000000) || !valid(c.deadline,1,10000000) ||
        !Array.isArray(c.times) || c.times.length!==3 || !c.times.every(v=>valid(v,1,3600)) ||
        !Object.keys(modes).every(k=>Object.hasOwn(modes[k],c[k]))) throw Error("Check the team size, workload and timing settings.");
  }
  // The sequence number breaks ties for waiting tasks. Worker ties use agent ID.
  class Queue {
    rows=[];
    before(a,b){return a.time<b.time || (a.time===b.time && a.id<b.id)}
    add(row) {
      const a=this.rows;
      let i=a.length;
      while(i>0) {
        const parent=(i-1)>>1;
        if (!this.before(row,a[parent])) break;
        a[i]=a[parent];
        i=parent;
      }
      a[i]=row;
    }
    take() {
      const a=this.rows, first=a[0], last=a.pop();
      if (a.length) {
        let i=0;
        while (2*i+1<a.length) {
          let k=2*i+1;
          if(k+1<a.length && this.before(a[k+1],a[k])) k++;
          if(!this.before(a[k],last)) break;
          a[i]=a[k];
          i=k;
        }
        a[i]=last;
      }
      return first;
    }
  }
  function allocation(c) {
    const n=c.agents-c.leads, base=Math.floor(n/3);
    return c.routing==="pooled"?[c.leads,n]:[c.leads,base+(n%3>0),base+(n%3>1),base];
  }
  function run(input) {
    check(input);
    const c={...input,times:[...input.times]};
    const count=c.cases;
    let nextAgent=1, sequence=0;
    const pools=allocation(c).map(size=>{
      const pool=new Queue();
      for(let i=0;i<size;i++) pool.add({id:nextAgent++,time:0});
      return pool;
    });
    const pending=new Queue();
    const schedule=(job,stage,time)=>pending.add({job,stage,time,id:sequence++});
    for(let i=0;i<count;i++) schedule(i,0,c.rate?Math.floor(i/c.rate):0);
    const rows=new Uint32Array(count*5*4); // ready, start, end, agent
    const done=new Uint8Array(count), last=new Uint32Array(count);
    const latency=new Uint32Array(count);
    const agents=new Uint32Array((c.agents+1)*3); // assignments, busy seconds, last case
    const stats={elapsed:0,passed:0,late:0,stale:0,fixed:0,active:0,busy:0,
      waits:[0,0,0,0,0],work:[0,0,0,0,0],slowest:1,example:0};
    const shared=c.memory==="shared";
    while(pending.rows.length) {
      const {job,stage,time}=pending.take();
      const control=stage===0||stage===4;
      const pool=pools[control?0:c.routing==="pooled"?1:stage];
      const worker=pool.take(), start=Math.max(time,worker.time);
      const base=job*20, pos=base+stage*4;
      // A private copy is stamped at delegation. With shared memory the third
      // task reads again when it starts. The final check uses review start time.
      const outdated=stage===4 && c.change>0 && start>=c.change && rows[base+(shared?13:2)]<c.change;
      const duration=control?1+(shared && stage===4?1+(outdated?2:0):0):c.times[stage-1];
      const end=start+duration;
      rows[pos]=time; rows[pos+1]=start; rows[pos+2]=end; rows[pos+3]=worker.id;
      stats.waits[stage]+=start-time;
      stats.work[stage]+=duration;
      stats.busy+=duration;
      const p=3*worker.id;
      if(agents[p]++===0) stats.active++;
      agents[p+1]+=duration;
      agents[p+2]=job+1;
      worker.time=end;
      pool.add(worker);
      if(stage===0) {
        schedule(job,1,end);
        if(c.order==="parallel") {schedule(job,2,end);schedule(job,3,end)}
      } else if(stage<4) {
        last[job]=Math.max(last[job],end);
        if(c.order==="serial" && stage<3) schedule(job,stage+1,end);
        if(++done[job]===3) schedule(job,4,last[job]);
      } else {
        latency[job]=end-rows[base];
        if(latency[job]>latency[stats.slowest-1]) stats.slowest=job+1;
        stats.elapsed=Math.max(stats.elapsed,end);
        if(outdated) {
          if(!stats.example) stats.example=job+1;
          if(shared) stats.fixed++; else stats.stale++;
        }
        if(latency[job]>c.deadline) stats.late++;
        else if(!outdated || shared) stats.passed++;
      }
    }
    latency.sort();
    stats.p95=latency[Math.ceil(count*0.95)-1];
    stats.utilization=Math.round(1000*stats.busy/(stats.elapsed*c.agents))/10;
    return {config:c,stats,rows,agents};
  }
  function inspect(run,id) {
    const {config:c,rows}=run;
    if(!Number.isInteger(id)||id<1||id>c.cases) throw Error("Choose an existing case.");
    const m=missions[c.mission], base=(id-1)*20;
    const stages=["Delegate",...m.tasks,"Combine results"].map((label,i)=>{
      const p=base+4*i;
      return {label,ready:rows[p],start:rows[p+1],end:rows[p+2],agent:rows[p+3]};
    });
    const arrival=stages[0].ready, end=stages[4].end;
    const shared=c.memory==="shared", updated=t=>c.change>0&&t>=c.change;
    const read=shared?stages[3].start:stages[0].end;
    const old=!updated(read)&&updated(stages[4].start);
    const stale=old&&!shared, fixed=old&&shared, late=end-arrival>c.deadline;
    return {id,stages,arrival,end,stale,fixed,late,passed:!late&&!stale,
      read,initial:updated(read)?m.current:m.old,final:fixed||updated(read)?m.current:m.old,
      expected:updated(stages[4].start)?m.current:m.old};
  }
  function agent(run,id) {
    const {config:c,stats,agents}=run;
    if(!Number.isInteger(id)||id<1||id>c.agents) throw Error("Choose an existing agent.");
    const p=id*3, busy=agents[p+1], counts=allocation(c);
    const role=id<=c.leads?"Coordinator":c.routing==="pooled"?"Any task":
      missions[c.mission].tasks[id<=c.leads+counts[1]?0:id<=c.leads+counts[1]+counts[2]?1:2];
    return {id,role,tasks:agents[p],busy,utilization:Math.round(1000*busy/stats.elapsed)/10,last:agents[p+2]};
  }
  return {missions,sizes,modes,defaults,allocation,run,inspect,agent};
}
const Swarm=createSwarmModel();
