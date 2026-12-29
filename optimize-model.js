// Minute events for one shift. All plans share the same demand and deadlines.
const Optimizer=(()=>{
  "use strict";
  const format="winnilab-architecture/1";
  const routes=["Quick only","Expert only","Quick → Expert"];
  const priorities=["Lowest cost","Fastest to goal","Most resolved"];
  const cases=["Normal","More work","More help","Both"];
  const fields={
    demand:["Requests per day",1,10000000],target:["Resolve at least (%)",1,100],
    deadline:["Hours to meet goal",1,8],budget:["Daily budget ($)",0,1000000000,0.01],
    quick:["Quick minutes",1,420],expert:["Expert minutes",1,420],
    quickCost:["Quick $ per call",0,100,0.0001],expertCost:["Expert $ per call",0,100,0.0001],
    quickFail:["Quick needs help (%)",0,100],expertFail:["Expert needs help (%)",0,100],
    hardFail:["Still need help after both (%)",0,100],
    limit:["Max agents",1,10000],people:["Max reviewers",0,100000],
    hosting:["$ per agent per day",0,10000,0.01],wage:["$ per reviewer per hour",0,10000,0.01],
    review:["Minutes per review",1,60],recovery:["Reviews that fix it (%)",0,100]
  };
  const presets=[
    ["Customer support","500,000 tickets about orders and returns",500000,98,8,200000,10000,500],
    ["Small help desk","1,000 password and access requests",1000,97,6,450,50,4],
    ["Invoice checks","20,000 invoices to verify before lunch",20000,99,4,15000,1000,60]
  ];
  function defaults(example=0) {
    const [,,demand,target,deadline,budget,limit,people]=presets[example];
    return {example,demand,target,deadline,budget,limit,people,quick:2,expert:5,
      quickCost:0.035,expertCost:0.22,quickFail:15,expertFail:4,hardFail:25,
      hosting:4,wage:38,review:6,recovery:90};
  }
  const validIndex=(i,list)=>Number.isInteger(i)&&i>=0&&i<list.length;
  function read(data) {
    const x=data?.inputs;
    if(data?.format!==format||!validIndex(x?.example,presets)||
       !validIndex(data.priority,priorities)||typeof data.robust!=="boolean")
      throw Error("Open the original JSON file from the last step of this lab.");
    const inputs={example:x.example};
    for(const [id,[label,min,max,step=1]] of Object.entries(fields)) {
      const v=x[id];
      if(!Number.isFinite(v)||v<min||v>max||Math.round(v/step)/Math.round(1/step)!==v)
        throw Error("Check the saved value for "+label+".");
      inputs[id]=v;
    }
    return {inputs,priority:data.priority,robust:data.robust};
  }

  // A worker handles one request at a time. Round cumulative handoffs so
  // splitting a batch across many minutes doesn't erase rare failures.
  function work(x,quick,expert,scenario) {
    const demand=scenario&1?Math.ceil(x.demand*1.25):x.demand;
    const rate=n=>Math.min(100,n+(scenario&2?5:0));
    const arrivals=new Array(481).fill(0),direct=new Array(481).fill(0);
    const finishes=new Array(421).fill(0);
    let first=0,sent=0,second=0,failed=0,free=expert;
    const duration=quick?x.quick:x.expert;
    const fail=rate(quick?x.quickFail:x.expertFail);
    for(let t=1;t<=420;t++) {
      if(t%duration===0&&first<demand) {
        const n=Math.min(quick||expert,demand-first);
        first+=n;
        const help=Math.round(first*fail/100)-sent;
        sent+=help;
        direct[t]+=n-help;
        if(!quick||!expert) arrivals[t]=help;
      }
      if(quick&&expert) {
        free+=finishes[t];
        second+=finishes[t];
        const help=Math.round(second*rate(x.hardFail)/100)-failed;
        failed+=help;
        arrivals[t]=help;
        direct[t]+=finishes[t]-help;
        const start=Math.min(free,sent-second-(expert-free));
        if(start&&t+x.expert<=420) {
          free-=start;
          finishes[t+x.expert]+=start;
        }
      }
    }
    const calls=Math.round((first*Math.round((quick?x.quickCost:x.expertCost)*10000)+
      second*Math.round(x.expertCost*10000))/100);
    return {arrivals,direct,demand,first,sent,second,calls,quick,expert};
  }
  function score(x,b,staff) {
    const {quick,expert,demand,first,second,sent,calls}=b;
    const {finishes,waiting,peak,reviewed}=Economics.reviewQueue({...x,staff},b.arrivals);
    const goal=Math.ceil(x.target*demand/100),agents=quick+expert;
    const hosting=Math.round(x.hosting*100)*agents,labor=Math.round(x.wage*100)*8*staff;
    const cost=calls+hosting+labor;
    let byAI=0,reviews=0,time=null,resolved=0;
    for(let t=1;t<=x.deadline*60;t++) {
      byAI+=b.direct[t];
      reviews+=finishes[t];
      resolved=byAI+Math.round(reviews*x.recovery/100);
      if(time===null&&resolved>=goal) time=t;
    }
    const affordable=cost<=Math.round(x.budget*100);
    return {route:quick?(expert?2:0):1,quick,expert,agents,staff,demand,first,second,sent,
      byAI,reviews,reviewed,waiting,peak,goal,time,resolved,hosting,labor,calls,cost,
      affordable,pass:affordable&&time!==null};
  }
  const simulate=(x,p,i=0)=>score(x,work(x,p.quick,p.expert,i),p.staff);
  const stress=(x,p)=>cases.map((_,i)=>simulate(x,p,i));

  // Sample across the full allowed range and around estimated throughput.
  // Use the same roster for every replay of a plan.
  function sizes(max,min,fit) {
    const values=new Set([min,max]);
    const add=n=>values.add(Math.max(min,Math.min(max,Math.ceil(n))));
    for(let n=1;n<=max;n*=2) add(n);
    for(let i=1;i<=12;i++) add(max*i/12);
    for(const factor of [.5,.75,.9,.95,.98,1,1.05,1.1,1.25,1.5,2]) add(fit*factor);
    return [...values].sort((a,b)=>a-b);
  }
  function search(x,robust=false) {
    const rows=[],seen=new Set(),minutes=Math.min(420,x.deadline*60);
    for(const share of [0,1,.1,.25,.5]) {
      const fit=x.demand/Math.max(1,Math.floor(minutes/(share===1?x.expert:x.quick)))/(share===1?1:1-share);
      for(const count of sizes(x.limit,1,fit)) {
        const expert=Math.round(count*share),quick=count-expert;
        const key=quick+"-"+expert;
        if(seen.has(key)) continue;
        seen.add(key);
        const b=work(x,quick,expert,0);
        const need=Math.max(0,b.arrivals.reduce((a,n)=>a+n,0)-(1-x.target/100)*x.demand);
        const staffFit=need*x.review/Math.max(1,x.deadline*60)/Math.max(.01,x.recovery/100);
        const extra=robust?[1,2,3].map(i=>work(x,quick,expert,i)):[];
        for(const staff of sizes(x.people,0,staffFit)) {
          const row=score(x,b,staff);
          row.match=row.pass&&extra.every(batch=>score(x,batch,staff).pass);
          rows.push(row);
        }
      }
    }
    return rows;
  }
  function rank(rows,priority) {
    const order=(a,b)=>(priority===1?a.time-b.time:priority===2?b.resolved-a.resolved:0)||
      a.cost-b.cost||a.time-b.time||b.resolved-a.resolved||a.agents-b.agents||a.staff-b.staff;
    const matches=rows.filter(r=>r.match).sort(order);
    const affordable=rows.filter(r=>r.affordable).sort((a,b)=>b.resolved-a.resolved||a.cost-b.cost);
    const cheapest=rows.filter(r=>r.time!==null).sort((a,b)=>a.cost-b.cost);
    const fallback=affordable[0]||[...rows].sort((a,b)=>a.cost-b.cost)[0];
    return {count:matches.length,best:matches[0]||fallback,cheapest:cheapest[0],
      alternatives:routes.map((_,i)=>matches.find(r=>r.route===i))};
  }
  return {format,fields,presets,defaults,read,routes,priorities,cases,simulate,stress,search,rank};
})();
