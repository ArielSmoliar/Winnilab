// One fictional business day. Costs are in USD cents unless explicitly labeled.
const Economics=(()=>{
  "use strict";
  const format="winnilab-agent-economics/1";
  const sizes=[100,1000,10000];
  const fields={
    demand:["Tasks per day",1,10000000],
    target:["Success goal (%)",1,100],
    baseline:["Current cost per success ($)",0,100000,0.01],
    duration:["Minutes per task",1,420],
    calls:["LLM calls per task",1,1000],
    price:["Cost per LLM call ($)",0,100,0.0001],
    hosting:["Hosting per agent per day ($)",0,10000,0.01],
    setup:["One-time setup ($)",0,1000000000,0.01],
    fail:["Tasks needing help (%)",0,100],
    recovery:["Reviews that fix the task (%)",0,100],
    staff:["People on shift",0,100000],
    review:["Minutes per review",1,60],
    wage:["Paid cost per hour ($)",0,10000,0.01],
    agents:["Agents to test",1,10000],
    volume:["Demand as % of normal",10,300],
    fault:["Tasks needing help (%)",0,100]
  };
  function read(file) {
    const x=file?.inputs;
    if(file?.format!==format||!["support","invoice","it"].includes(x?.example))
      throw Error("Choose a Winnilab economics plan saved in the last step.");
    const clean={example:x.example};
    for(const [k,[name,min,max,step=1]] of Object.entries(fields)) {
      const v=x[k];
      if(!Number.isFinite(v)||v<min||v>max||Math.round(v/step)/Math.round(1/step)!==v)
        throw Error("Check the saved value for "+name+". Try the original download.");
      clean[k]=v;
    }
    return clean;
  }

  // The first batch starts at opening. Group simultaneous arrivals so runtime
  // depends on minutes per shift, not on the number of requests or agents.
  function simulate(x,agents=x.agents,demand=x.demand,fail=x.fail) {
    const arrivals=new Array(481).fill(0);
    let tried=0, escalated=0;
    for(let t=x.duration;t<=420&&tried<demand;t+=x.duration) {
      tried+=Math.min(agents,demand-tried);
      const total=Math.round(tried*fail/100);
      arrivals[t]=total-escalated;
      escalated=total;
    }
    const {queue,waiting,peak,reviewed,needed}=reviewQueue(x,arrivals);
    const fixed=Math.round(x.hosting*100)*agents;
    const people=Math.round(x.wage*100)*8*x.staff;
    const llm=Math.round(tried*x.calls*Math.round(x.price*10000)/100);
    const daily=fixed+people+llm;
    const direct=tried-escalated, rescued=Math.round(reviewed*x.recovery/100);
    const success=direct+rescued, unstarted=demand-tried, unresolved=reviewed-rescued;
    const meets=success*100>=demand*x.target;
    const equivalent=Math.round(x.baseline*100)*success;
    const margin=equivalent-daily, upfront=Math.round(x.setup*100);
    const payback=margin>0?Math.ceil(upfront/margin):null;
    const unit=success?daily/success:null;
    return {queue,agents,demand,fail,tried,escalated,reviewed,peak,waiting,needed,unstarted,unresolved,
      direct,rescued,success,meets,unit,llm,fixed,people,daily,equivalent,margin,payback};
  }
  function reviewQueue(x,arrivals) {
    const finishes=new Array(481).fill(0);
    const queue=[0];
    let waiting=0,peak=0,free=x.staff,reviewed=0,suffix=0,needed=0;
    for(let t=1;t<=480;t++) {
      free+=finishes[t];
      waiting+=arrivals[t];
      if(t+x.review<=480) {
        const take=Math.min(free,waiting);
        waiting-=take;
        free-=take;
        finishes[t+x.review]+=take;
      }
      queue.push(waiting);
      peak=Math.max(peak,waiting);
      reviewed+=finishes[t];
    }
    // Every suffix of same-duration reviews must fit between arrival and close.
    // Scheduling backwards into the latest slots gives the exact minimum roster.
    for(let t=420;t>=1;t--) {
      suffix+=arrivals[t];
      if(arrivals[t]) needed=Math.max(needed,Math.ceil(suffix/Math.floor((480-t)/x.review)));
    }
    return {queue,waiting,peak,reviewed,needed,finishes};
  }
  function compare(x) {
    const rows=[...new Set([...sizes,x.agents])].sort((a,b)=>a-b).map(n=>simulate(x,n));
    const winner=rows.filter(r=>r.meets).sort((a,b)=>a.unit-b.unit||a.daily-b.daily||a.agents-b.agents)[0];
    return {rows,winner,chosen:rows.find(r=>r.agents===x.agents)};
  }
  function stress(x) {
    const load=Math.max(1,Math.round(x.demand*x.volume/100));
    return [["Normal",x.demand,x.fail],["Demand change",load,x.fail],["Failure change",x.demand,x.fault],
      ["Both changes",load,x.fault]].map(([label,d,f])=>({label,...simulate(x,x.agents,d,f)}));
  }
  return {format,fields,sizes,read,reviewQueue,simulate,compare,stress};
})();
