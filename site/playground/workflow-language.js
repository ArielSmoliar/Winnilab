// Compile a plain English sequence into bounded data. Keep unfamiliar actions as
// user-editable steps. Never interpret instructions as code or call outside tools.
const WorkflowLanguage = (() => {
  "use strict";
  const examples = {
    Refunds: "6 requests arrive together. An agent checks the receipt in 2 minutes, then issues a refund in 1 minute and emails the customer in 1 minute. Every third refund loses its confirmation. Retry after 3 minutes.",
    Support: "12 tickets arrive every 2 minutes. Two agents sort each ticket in 1 minute and draft a reply in 3 minutes. A person reviews each draft in 6 minutes. An agent sends the reply in 1 minute. Finish within 20 minutes.",
    Deliveries: "8 packages arrive together. Two agents print labels in 2 minutes, then book a courier in 3 minutes. Every second booking fails before it goes through. Pause for help after 5 minutes.",
    Publishing: "5 articles arrive at once. An agent drafts an article in 10 minutes. An editor checks the facts in 8 minutes, then approves the article in 2 minutes. The agent publishes it in 1 minute."
  };
  const numbers = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split(" ");
  const ordinals = "first second third fourth fifth sixth seventh eighth ninth tenth".split(" ");
  const scale = {sec:1, min:60, hr:3600, day:86400};
  const unitKey = u => /^(s|sec)/i.test(u) ? "sec" : /^m/i.test(u) ? "min" : /^d/i.test(u) ? "day" : "hr";
  const clock = String.raw`(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|[smh])\b`;
  const time = String.raw`(\d+(?:\.\d+)?)\s*(${clock})`;
  const matchTime = (prefix,flags="i") => new RegExp(prefix+time,flags);
  // Split "read and reply" while preserving objects like "name and address".
  const verbs = new Set((
    "accept add analyse analyze answer approve archive ask assemble assess assign audit bill book " +
    "build buy calculate call cancel categorise categorize charge check choose classify clean close " +
    "collect combine compare compose confirm contact convert coordinate count create credit decide " +
    "decline delete deliver deny deploy design detect dispatch distribute download draft edit email " +
    "enrich enter escalate evaluate execute extract fetch file fill filter find flag follow format " +
    "forward fulfil fulfill gather generate hand handle identify index inspect interview invite " +
    "issue label list load log look make mark match measure merge monitor move notify open order " +
    "pack package parse pass pause pay pick place plan post prepare present price print prioritise " +
    "prioritize process produce promote proofread provide publish pull push qualify query queue " +
    "quote rank read receive recommend reconcile record recruit refund reject remove repair reply " +
    "report request reroute research reserve resolve respond retrieve retry return review rewrite " +
    "route run save scan schedule score screen search select send share ship sign sort split start " +
    "store submit suggest summarise summarize sync tag take test track transcribe transfer transform " +
    "translate triage trigger turn update upload use validate verify wait write"
  ).split(" "));
  function startsAction(s) {
    if (/^(?:(?:a|an|the|my|our|\d+)\s+)?(?:agents?|assistants?|humans?|people|person|reviewers?|editors?|managers?|bots?|staff|workers?|operators?|i|we|they|it)\b/i.test(s)) return true;
    const word=s.toLowerCase().split(/\s/)[0];
    return [word,word.replace(/s$/,""),word.replace(/es$/,""),word.replace(/ies$/,"y")].some(w=>verbs.has(w));
  }
  const human = /\b(?:human|person|people|staff|manager|supervisor|editor|operator|reviewer|nurse|clerk|employee|technician|manual|specialist|accountant|lawyer|recruiter)s?\b/i;
  const lost = /\b(?:lost|loses?|losing|missing|never (?:arrives?|hears?|receives?|comes?|replies)|no (?:reply|response|confirmation|receipt)|time[sd]?[\s-]?out|timeouts?|dropped|disappears?)\b/i;
  const outage = /\b(?:fail(?:s|ed|ure)?|outage|unavailable|offline|crashes?|down|rejected)\b/i;
  const slow = /\b(?:slow(?:er|s)?|delays?|delayed|extra|additional|longer|late)\b/i;
  const recovery = /\b(?:retr(?:y|ies|ied)|tr(?:y|ies) again|check(?:s)? (?:the )?(?:records?|history|status|ledger) first|pause for help|stop and ask|do not retry|never retry)\b/i;
  function normalize(text) {
    return text.replace(/\bhalf an? hour\b/gi,"30 minutes").replace(/\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty)\b/gi,
      n=>String(numbers.indexOf(n.toLowerCase())))
      .replace(/\b(?:a|an)\s+(?=second\b|minute\b|hour\b|day\b)/gi,"1 ")
      .replace(/\bevery (other|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth)\b/gi,(_,v)=>
        "every "+(v.toLowerCase()==="other"?2:ordinals.indexOf(v.toLowerCase())+1)+"th");
  }
  function frequency(s) {
    const rate=Number(s.match(/\b(\d+(?:\.\d+)?)\s*%/)?.[1]);
    if (rate>0 && rate<=100) return Math.round(100/rate);
    const n=s.match(/\b(?:every\s+(\d+)(?:st|nd|rd|th)\b|1 (?:in|out of) (\d+)\b)/i);
    return n ? Number(n[1]||n[2]) : 1;
  }
  function split(text) {
    return text.split(/(?:[!?\n;→]+|->|\.(?!\d)|,\s*(?:and\s+)?|\b(?:and\s+)?(?:then|next|finally|after that|followed by)\b)/i)
      .flatMap(s=>{
        const bits=s.split(/\s+and\s+/i);
        const result=[bits.shift()];
        for(const bit of bits) {
          if (startsAction(bit) || recovery.test(bit)) result.push(bit);
          else result[result.length-1]+=" and "+bit;
        }
        return result;
      })
      .map(s=>s.replace(/^\s*(?:[-•*]\s*|(?:first|then|next|finally|and)\s+|\d+\)\s*)/i,"").trim())
      .filter(s=>s && !/^(?:first|finally|\d+)$/i.test(s));
  }

  function parse(input) {
    const raw=input.trim();
    if (raw.length>1600 || !/[a-z]{2}/i.test(raw) || raw.split(/\s+/).length<2 || /^(?:hello|hi|test|foo|my workflow|help me|i need help)\b[\s!?.]*(?:world|there|me|please|bar)?[!?.]*$/i.test(raw))
      throw Error("Describe at least one action, like “An agent checks a receipt.” You can also pick an example.");
    const text=normalize(raw)
      .replace(/^(?:i (?:want|need|have|built)|we (?:want|need|have)) (?:to (?:create|build|simulate) )?(?=(?:an? |my |our )?(?:ai |support |coding |customer support )?(?:agent|assistant|bot|workflow)\b)/i,"")
      .replace(/^(?:an? |my |our )?workflow (?:that|where|to) /i,"")
      .replace(/\b(ai|customer support|support|coding|sales|software) (agents?|bots?|assistants?)\b/gi,"$2");
    const notes=[];
    const foundTimes=Array.from(text.matchAll(matchTime("","gi")));
    const smallest=Math.min(...foundTimes.map(m=>scale[unitKey(m[2])]));
    const unit=smallest===1 || foundTimes.some(m=>m[1].includes(".")) ? "sec" :
      smallest===86400 ? "day" : smallest===3600 ? "hr" : "min";
    function duration(match) {
      if (!match) return 0;
      return Math.max(1, Math.round(Number(match[1])*scale[unitKey(match[2])]/scale[unit]));
    }
    function bound(n,max,what,min=1) {
      if (n<min || n>max) notes.push(what+" adjusted to fit the range "+min+"–"+max+".");
      return Math.max(min,Math.min(max,n));
    }
    const agents=text.match(/\b(\d+)\s+(?:AI |coding |software )?(?:agents?|bots?|assistants?|robots?)\b/i);
    const people=text.match(/\b(\d+)\s+(?:human )?(?:humans?|reviewers?|people|persons?|editors?|managers?|operators?|specialists?|staff|workers?)\b/i);
    // Ignore worker counts, money, durations and retries before matching the
    // batch. Accept new nouns such as "widgets" as readily as "tickets".
    const quantities = text.replace(/\b\d+\s+(?:AI |coding |software |human )?(?:agents?|assistants?|robots?|bots?|humans?|reviewers?|people|persons?|editors?|managers?|operators?|specialists?|workers?|staff|ms|seconds?|minutes?|hours?|days?|secs?|mins?|hrs?|times?|retries|steps?|dollars?|USD|s|m|h)\b/gi," ")
      .replace(/[$€£]\s*[\d,.]+|\b\d+\s+(?:in|out of)\s+\d+/gi," ");
    const count=quantities.match(/\b(\d+)\s+((?:[a-z-]+\s+){0,2}?[a-z-]+s)\b/i)
      || quantities.match(/\b(\d+)\s+((?:[a-z-]+\s+){0,2}?[a-z-]+)\s+(?:arrive|come in|at once|together)\b/i);
    const gap=text.match(matchTime(String.raw`\b(?:every |interval of |spaced by )`));
    const deadline=text.match(matchTime(String.raw`\b(?:within |deadline (?:of |is )?|under |no more than |at most |in less than )`));
    const plan={
      unit, count:bound(Number(count?.[1]??1),100,"Batch size"),
      agents:bound(Number(agents?.[1]??1),24,"Agents"), people:bound(Number(people?.[1]??1),24,"People"),
      gap:bound(duration(gap),86400,"Arrival gap",0),
      deadline:bound(duration(deadline),86400,"Time limit",0),
      steps:[], fault:"none", at:0, every:1, wait:3,
      policy:/\b(?:never retry|do not retry|don't retry|pause|stop and ask|ask for help|stop on failure)\b/i.test(text) ? "stop" :
        /\b(?:verif(?:y|ies)|check(?:s)?|look(?:s)? up)\b[^.]{0,42}\b(?:first|before (?:retry|trying)|history|ledger|status|records?)\b/i.test(text) ? "check" : "retry"
    };
    let role="agent", risk="", riskAt=0;
    const inferred=new Set();
    const clauses=split(text).flatMap(s=>{
      // Make an explicit handoff visible as a separate human action.
      const handoff=s.match(/\bto (?:an? |the )?(human|person|manager|reviewer|editor|specialist)(?: reviewer)? for (?:a |an |manual )?(review|approval|verification)\b/i);
      if (!handoff) return [s];
      notes.push("Added a person for the handoff. Set its frequency if only some items need it.");
      const task={review:"reviews",approval:"approves",verification:"verifies"}[handoff[2].toLowerCase()];
      return [s.slice(0,handoff.index)+handoff[0].split(/ for /i)[0], "A person "+task+" the item"+s.slice(handoff.index+handoff[0].length)];
    });
    for (let str of clauses) {
      const type=lost.test(str) ? "lost" : outage.test(str) ? "outage" : slow.test(str) ? "slow" : "none";
      if (type!=="none" && !/^(?:write|prepare|send) (?:a |an )?(?:late|delay)/i.test(str)) {
        if (risk) notes.push("Only one disruption is simulated at a time.");
        plan.fault=type;
        risk=str;
        riskAt=plan.steps.length-1;
        plan.every=bound(frequency(str),100,"Disruption frequency");
        const t=duration(str.match(matchTime("")));
        if(t) plan.wait=bound(t,86400,"Delay");
        // Keep an action preceding a failure in the same clause.
        str=str.split(/\s+(?:but|when|if|and (?:the |its )?(?:reply|confirmation))\s+/i)[0];
        if (lost.test(str)||outage.test(str)||slow.test(str)) continue;
      }
      if (recovery.test(str)) {
        const t=duration(str.match(matchTime("")));
        if (t) plan.wait=bound(t,86400,"Response wait");
        continue;
      }
      if (/^(?:(?:we |i )?(?:get |receive |have )?)?\d+ (?:[\w-]+ ){0,3}(?:arriv\w*|at once|together|come in|per (?:day|minute|hour)|each (?:day|minute|hour)|every \d+ )/i.test(str)
          || /^(?:finish|complete|respond|reply|resolve|deadline|all .+ must|each .+ must|we (?:need|want)|within)\b/i.test(str) && deadline && str.includes(deadline[0])
          || /^(?:there are |we have |with )?\d+ (?:AI )?(?:agents?|humans?|people|reviewers?|workers?)$/i.test(str)) continue;
      if (gap) str=str.replace(gap[0],"");
      if (deadline) str=str.replace(deadline[0],"");
      const timing=str.match(matchTime(""));
      if (timing && plan.steps.length && /^(?:this|it|that|each(?: step)?|the step|this step) (?:takes?|lasts?|needs?)\b/i.test(str)) {
        inferred.delete(plan.steps.length);
        plan.steps.at(-1).duration=bound(duration(timing),86400,"Step time");
        continue;
      }
      const each=frequency(str);
      const prefix=str.match(/^(?:an? |the |my |our |\d+ )?(?:(?:ai|coding|support|sales|human) )?(?:ai|agents?|assistants?|bots?|robots?|person|people|humans?|managers?|supervisors?|operators?|editors?|reviewers?|staff|specialists?|nurses?|employees?|clerks?|accountants?|technicians?|recruiters?)\b/i)?.[0];
      if (prefix) role=human.test(prefix) ? "human" : "agent";
      else if (/\b(?:by a human|manually|manual approval|human approval)\b/i.test(str)) role="human";
      let name=str.replace(/^(?:i (?:want|need)(?: to)? |please |simulate |build (?:a )?workflow (?:where|that) )+/i,"");
      if (prefix) name=name.slice(prefix.length).replace(/^\s*(?:that |who |will |must |should |needs? to |has to |to |can |is )*/i,"");
      else name=name.replace(/^(?:an? |my |our |the )?(?:ai )?agent (?:that |who |to |will |should )?/i,"").replace(/^(?:it |they |we |i )/i,"");
      if (count && name.includes(count[0])) name=name.replace(count[0],"each "+count[2].replace(/ies$/i,"y").replace(/(?<!s)s$/i,""));
      if (timing) name=name.replace(timing[0],"").replace(/\s+(?:in|for|takes?|needs?|lasting|after|per)\s*(?:each|per item)?$/i,"");
      name=name.replace(/\bevery \d+(?:st|nd|rd|th)\b/gi,"each").replace(/\s+/g," ").replace(/^[\s:()-]+|[\s:()-]+$/g,"");
      if (!name || /^(?:for |per )?(?:each|item|each item|takes?)$/i.test(name)) continue;
      if (name.length>120) throw Error("One action is too long. Split it into shorter sentences with “then” or a line break.");
      if (plan.steps.length===12) throw Error("Try up to 12 actions at a time. Split a longer workflow into smaller runs.");
      const isWait=/^(?:wait|pause|sleep)s?\b/i.test(name);
      const taskRole=isWait ? "delay" : role;
      if (!timing) inferred.add(plan.steps.length+1);
      plan.steps.push({name:name[0].toUpperCase()+name.slice(1),role:taskRole,
        duration:bound(duration(timing)||(taskRole==="human"?5:2),86400,"Step time"),
        each:bound(each,100,"Step frequency")});
    }
    if (plan.steps.length && plan.steps.every(s=>s.each>1)) {
      plan.steps[0].each=1;
      notes.push("The first step runs for every item. Add an earlier action to make this step optional.");
    }
    if (!plan.steps.length) throw Error("Add what happens to each item. For example, “An agent reads each ticket, then drafts a reply.”");
    if (raw.includes("%")) notes.push("Percentages are approximated using every Nth item. Check the frequency before running.");
    if (risk) {
      const words=s=>(s.toLowerCase().match(/[a-z]{4,}/g)||[]).map(w=>w.replace(/(?:ing|ed|s)$/,""));
      const match=plan.steps.findIndex(s=>words(s.name).some(w=>words(risk).includes(w) && !["each","after","with","every","first","from","then","check","request","item"].includes(w)));
      plan.at=match>=0 ? match : Math.max(0,riskAt);
      notes.push("Check which action is affected. Only its first attempt can go wrong.");
    }
    if (/\b(?:retry|retries|try again) (?:twice|\d+|until|up to)\b/i.test(text))
      notes.push("This model allows one retry per item.");
    if (plan.fault!=="none" && plan.every>plan.count)
      notes.push("No item reaches the disruption yet. Increase the number of items or reduce the frequency number.");
    if (inferred.size) notes.push("Estimated time for "+(inferred.size===1?"step ":"steps ")+[...inferred].join(", ")+". Defaults are 2 "+Workflow.units[unit]+" for an agent or timer and 5 for a person.");
    if (!count) notes.push("Starting with one item. Change the batch size to see a queue.");
    if (/\b(?:if|unless|urgent|complex|otherwise|or|parallel|simultaneously|depends|more than|greater than)\b|[$€£%]/i.test(raw))
      notes.push("Review conditions manually. Each item follows one sequence. Use frequency to approximate exceptions. Prices and decision rules are not evaluated.");
    if (/\b(?:per|each) (?:day|hour|week|minute)\b/i.test(raw)) notes.push("This runs one batch. Check how far apart the items arrive.");
    return {plan:Workflow.copy(plan), notes:[...new Set(notes)]};
  }
  return {examples,parse};
})();
