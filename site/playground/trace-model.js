// Local timing-only importer. Project records onto an allowlist before use.
// Subtract epoch timestamps as integers. Internal relative times are nanoseconds.
const TraceLab=(()=>{
  "use strict";
  const maxBytes=10*1024*1024, maxRows=20000, day=86400000;
  const units=1000000;
  const sample=[
    {name:"Find customer",start_ms:0,end_ms:80,status:"ok"},
    {name:"Look up order",start_ms:80,end_ms:580,status:"timeout"},
    {name:"Read return policy",start_ms:80,end_ms:320,status:"ok"},
    {name:"Retry order lookup",start_ms:680,end_ms:830,status:"ok"},
    {name:"Draft reply",start_ms:830,end_ms:1050,status:"ok"}
  ];
  const columns=["name","start_ms","end_ms","status"];
  const template=[columns.join(","),...sample.map(row=>columns.map(k=>row[k]).join(","))].join("\n");
  const check=(ok,message)=>{if(!ok) throw Error(message)};
  const obj=v=>v!==null&&typeof v==="object"&&!Array.isArray(v);
  const list=(v,what)=>{
    check(Array.isArray(v)&&v.length>0,`Expected at least one ${what}. Check the export structure.`);
    return v;
  };
  const ms=n=>n/units;
  function ticks(value,reason) {
    const n=Number(value);
    check((typeof value==="number"||typeof value==="string"&&/^\d+(?:\.\d+)?$/.test(value.trim()))&&
      Number.isFinite(n)&&n>=0&&n<=7*day,reason);
    return Math.round(n*units);
  }
  function timestamp(s,error) {
    const match=typeof s==="string"&&s.match(/^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d{1,9}))?(Z|[+-]\d\d:\d\d)$/);
    check(match,error);
    const base=Date.parse(match[1]+match[3]);
    check(Number.isFinite(base)&&base>=0,error);
    return BigInt(base)*1000000n+BigInt((match[2]||"").padEnd(9,"0"));
  }
  function nanos(value,error) {
    check((typeof value==="string"&&/^\d{1,20}$/.test(value))||
      (Number.isSafeInteger(value)&&value>=0),error);
    return BigInt(value);
  }
  function csv(text) {
    // Support escaped double quotes and embedded commas. Require one line per call.
    function fields(line,n) {
      const cells=[];
      let cell="",quoted=false,closed=false;
      for(let i=0;i<line.length;i++) {
        const ch=line[i];
        if(quoted) {
          if(ch!=='"') cell+=ch;
          else if(line[i+1]==='"') {cell+='"';i++}
          else {quoted=false;closed=true}
        } else if(ch===",") {cells.push(cell.trim());cell="";closed=false}
        else if(ch==='"'&&!cell&&!closed) quoted=true;
        else {
          check(ch!=='"'&&!closed,`Check the quotes on CSV line ${n}.`);
          cell+=ch;
        }
      }
      check(!quoted,`Close the quote on CSV line ${n}. Use one line per call.`);
      return [...cells,cell.trim()];
    }
    const lines=text.split(/\r?\n/).filter(x=>x.trim());
    check(lines.length<=maxRows+1,"Choose up to 20,000 calls.");
    const headers=fields(lines.shift(),1);
    check(new Set(headers).size===headers.length&&["name","start_ms","end_ms"].every(h=>headers.includes(h)),
      "CSV needs a header with name, start_ms and end_ms. Download the template for an example.");
    return lines.map((line,i)=>{
      const cells=fields(line,i+2);
      check(cells.length===headers.length,`CSV line ${i+2} has the wrong number of columns.`);
      return Object.fromEntries(headers.map((h,k)=>[h,cells[k]]));
    });
  }

  function parse(raw, projectSpan=null) {
    check(typeof raw==="string"&&raw.trim(),"Choose a file or paste an export first.");
    check(raw.length<=maxBytes&&new Blob([raw]).size<=maxBytes,"Choose a file under 10 MB. Export fewer runs and omit request bodies.");
    const text=raw.trim();
    let data, format="JSON", saved=null;
    if(/^[\[{]/.test(text)) {
      try {data=JSON.parse(text)}
      catch {
        const lines=text.split(/\r?\n/).filter(x=>x.trim());
        check(lines.length>1&&lines.length<=maxRows,"Check the JSON syntax. Use a JSON array or one object per line.");
        data=lines.map((s,i)=>{
          try {return JSON.parse(s)}
          catch {throw Error(`Check JSON line ${i+1}. Paste the complete export or use the CSV template.`)}
        });
        format="JSON Lines";
      }
    } else {data=csv(text);format="CSV"}
    const groups=new Map();
    let count=0;
    function add(group,record,type="flat") {
      check(++count<=maxRows,"Choose up to 20,000 calls. Export fewer runs.");
      const where=`Call ${count}`;
      check(obj(record),where+" must be an object.");
      const r=record;
      const otel=type==="otel", smith=type==="smith", fuse=type==="fuse";
      const provider=otel||smith||fuse;
      let start,end,id,parent,status="unknown",name=r.name;
      if(otel) {
        const error=where+" needs startTimeUnixNano and endTimeUnixNano. Put nanoseconds in quotes to preserve precision.";
        start=nanos(r.startTimeUnixNano,error);
        end=nanos(r.endTimeUnixNano,error);
        id=r.spanId;parent=r.parentSpanId;
        check(typeof group==="string"&&/^[a-f0-9]{32}$/i.test(group)&&!/^0+$/.test(group)&&
          typeof id==="string"&&/^[a-f0-9]{16}$/i.test(id)&&!/^0+$/.test(id)&&
          (!parent||typeof parent==="string"&&/^[a-f0-9]{16}$/i.test(parent)),where+" needs valid OpenTelemetry IDs.");
        group=group.toLowerCase();id=id.toLowerCase();parent=parent?parent.toLowerCase():null;
        const code=r.status?.code;
        if([1,"OK","STATUS_CODE_OK"].includes(code)) status="ok";
        if([2,"ERROR","STATUS_CODE_ERROR"].includes(code)) status="error";
        if(Array.isArray(r.attributes)&&r.attributes.some(a=>a?.key==="winnilab.outcome"&&a.value?.stringValue==="timeout")) status="timeout";
      } else if(smith||fuse) {
        const error=where+" needs complete ISO start and end times including a time zone.";
        start=timestamp(smith?r.start_time:r.startTime,error);
        end=timestamp(smith?r.end_time:r.endTime,error);
        id=r.id;
        parent=smith?r.parent_run_id??(Array.isArray(r.parent_run_ids)?r.parent_run_ids.at(-1):null):r.parentObservationId;
        status=r.error||r.level==="ERROR"?"error":r.metadata?.wl_outcome??r.status;
      } else {
        const error=where+" needs start_ms and end_ms as milliseconds from 0 to 604800000.";
        start=BigInt(ticks(r.start_ms,error));
        end=BigInt(ticks(r.end_ms,error));
        status=r.status??r.outcome;
        if(type==="studio") name="Attempt "+(groups.get(group)?.length+1||1);
        check(typeof name==="string"&&name.trim(),where+" needs a name. Use a short neutral label.");
      }
      check(end>=start,where+" ends before it starts. Check the two timestamps.");
      check(typeof group==="string"&&group.trim()&&group.length<=256,where+" needs a valid trace ID.");
      if(provider) check(typeof id==="string"&&id.length>0&&id.length<=256&&
        (parent==null||typeof parent==="string"&&parent.length<=256),where+" needs a span ID and a valid parent reference.");
      const key=typeof status==="string"?status.toLowerCase():"";
      status=["ok","success","completed"].includes(key)?"ok":["failed","failure","error","cancelled","canceled"].includes(key)?"error":
        key==="timeout"?"timeout":"unknown";
      if(!groups.has(group)) groups.set(group,[]);
      const link=otel&&projectSpan?projectSpan(r):undefined;
      groups.get(group).push({id,parent,start,end,status,link,name:typeof name==="string"?name.slice(0,100).replace(/[\u0000-\u001f\u202a-\u202e\u2066-\u2069]/g," ").trim():""});
    }
    if(data?.format==="winnilab-trace-replay/1") {
      saved=data.experiment;
      check(obj(saved),"This report is missing the experiment. Choose the original download.");
      data=list(data.calls,"recorded call").map((r,i)=>({...r,name:"Call "+(i+1)}));
      format="Winnilab replay";
    }
    const many=Array.isArray(data)?data:[data];
    const first=many[0];
    if(first?.resourceSpans) {
      format="OpenTelemetry JSON";
      for(const envelope of many) for(const rs of list(envelope?.resourceSpans,"resource"))
        for(const scope of list(rs?.scopeSpans,"scope"))
          for(const r of list(scope?.spans,"span")) add(r?.traceId,r,"otel");
    } else if(data?.format==="winnilab-studio-trace/1") {
      format="Winnilab Studio";
      for(const op of list(data.operations,"operation")) {
        check(!groups.has(op?.operation_id),"Duplicate Studio operation ID. Use one group per operation.");
        for(const r of list(op?.attempts,"attempt")) add(op.operation_id,r,"studio");
      }
    } else if(data?.runs||first?.start_time!=null) {
      format="LangSmith runs";
      for(const r of list(data.runs??many,"run")) add(r?.trace_id,r,"smith");
    } else if(data?.data||data?.observations||first?.startTime!=null) {
      format="Langfuse observations";
      for(const r of list(data.data??data.observations??many,"observation")) add(r?.traceId,r,"fuse");
    } else {
      for(const r of list(data?.calls??many,"call")) add(r?.trace_id??"single",r);
    }
    const runs=Array.from(groups.values(),(rows,i)=>{
      const ids=new Map(), containers=new Set(), visited=new Set();
      let missing=0;
      for(const row of rows) if(row.id) {
        check(!ids.has(row.id),`Run ${i+1} repeats a span ID. Export each span once.`);
        ids.set(row.id,row);
      }
      for(const row of ids.values()) {
        if(row.parent&&!ids.has(row.parent)) missing++;
        if(row.parent&&ids.has(row.parent)) containers.add(row.parent);
        let current=row;
        const path=new Set();
        while(current&&!visited.has(current.id)) {
          check(!path.has(current.id),`Run ${i+1} has a loop in its parent links. Check the IDs.`);
          path.add(current.id);
          current=ids.get(current.parent);
        }
        for(const id of path) visited.add(id);
      }
      const sorted=rows.slice().sort((a,b)=>a.start<b.start?-1:a.start>b.start?1:0);
      const last=rs=>rs.reduce((t,r)=>r.end>t?r.end:t,0n);
      const total=last(rows)-sorted[0].start;
      check(total<=BigInt(7*day*units),`Run ${i+1} spans more than seven days. Select a shorter period.`);
      const leaves=sorted.filter(r=>!containers.has(r.id));
      const origin=leaves[0].start;
      const calls=leaves.map(r=>({name:r.name,start:Number(r.start-origin),end:Number(r.end-origin),status:r.status,...(r.link?{link:r.link}:{})}));
      return {calls,total:Number(total),missing,parents:containers.size};
    });
    if(saved) {
      check(runs.length===1,"Use one run per saved experiment.");
      saved={index:saved.index,duration:ticks(saved.duration_ms,"Check the saved duration."),mode:saved.mode,
        target:ticks(saved.target_ms,"Check the saved time goal.")};
      simulate(runs[0].calls,saved);
    }
    return {format,runs,saved};
  }
  function measure(calls) {
    let elapsed=0,longest=0,errors=0,unknown=0;
    calls.forEach((r,i)=>{
      elapsed=Math.max(elapsed,r.end);
      if(r.end-r.start>calls[longest].end-calls[longest].start) longest=i;
      if(["error","timeout"].includes(r.status)) errors++;
      if(r.status==="unknown") unknown++;
    });
    return {elapsed,longest,errors,unknown};
  }
  function simulate(calls,{index,duration,mode,target}) {
    check(Number.isInteger(index)&&index>=0&&index<calls.length&&["follow","fixed"].includes(mode)&&
      Number.isSafeInteger(duration)&&duration>=0&&duration<=7*day*units&&Number.isSafeInteger(target)&&target>0&&target<=7*day*units,
      "Choose a call, a duration and a positive time goal of up to seven days.");
    const selected=calls[index], delta=duration-(selected.end-selected.start);
    let shifted=0;
    const result=calls.map((r,i)=>{
      if(i===index) return {...r,end:r.start+duration};
      if(mode==="follow"&&r.start>=selected.end&&i>index&&delta!==0) {
        shifted++;
        return {...r,start:r.start+delta,end:r.end+delta};
      }
      return {...r};
    });
    return {calls:result,shifted,elapsed:measure(result).elapsed};
  }
  function report(calls,experiment) {
    const {index,duration,target,mode}=experiment;
    const alt=simulate(calls,experiment);
    // Never include names, source IDs, absolute timestamps, payloads or user text.
    return {format:"winnilab-trace-replay/1",calls:calls.map(r=>({start_ms:ms(r.start),end_ms:ms(r.end),status:r.status})),
      experiment:{index,duration_ms:ms(duration),target_ms:ms(target),mode},
      result:{recorded_ms:ms(measure(calls).elapsed),simulated_ms:ms(alt.elapsed),shifted:alt.shifted}};
  }
  return {parse,measure,simulate,report,ms,units,maxBytes,sample,template};
})();
