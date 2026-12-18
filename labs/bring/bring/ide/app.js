(() => {
"use strict";
const api=window.ide;
const $=id=>document.getElementById(id);
const icons={
  open:"M3 19V5h7l2 3h9v3M3 19l3-8h16l-3 8H3Z",
  save:"M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5",
  agent:"M4 6h16v14H4ZM12 6V2M8 12v1m8-1v1M1 11v4m22-4v4M10 17h4",
  sliders:"M4 7h4m4 0h8M4 17h9m4 0h3M8 5h4v4H8Zm5 10h4v4h-4Z",
  play:"M6 4v16l13-8Z",layers:"M2 7l10-5 10 5-10 5zm0 5 10 5 10-5M2 17l10 5 10-5",
  fork:"M5 5a2 2 0 1 0 4 0a2 2 0 1 0-4 0M7 7v10m0-3c0-5 10-2 10-7m-2-2a2 2 0 1 0 4 0a2 2 0 1 0-4 0M5 19a2 2 0 1 0 4 0a2 2 0 1 0-4 0",
  inspect:"M14 14l7 7M3 10a7 7 0 1 0 14 0a7 7 0 1 0-14 0",
  pass:"M4 12l5 5L20 6",fail:"M6 6l12 12M6 18 18 6",alert:"M12 4v10m0 5v1"
};
function node(tag,text="",cls=""){
  const el=document.createElement(tag);
  el.className=cls; el.textContent=text;
  return el;
}
function icon(name){
  const el=node("i");
  el.innerHTML='<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="'+icons[name]+'"/></svg>';
  return el;
}
document.querySelectorAll("[data-icon]").forEach(e=>e.replaceWith(icon(e.dataset.icon)));
const title=s=>s.charAt(0).toUpperCase()+s.slice(1);
const pretty=obj=>JSON.stringify(obj,null,2);
const stages={send:"Send",lookup:"Lookup",decide:"Decision",retry:"Retry",finish:"Finish",summary:"Summary"};
const descriptions=new Map([
  ["retry","Send again if the two receipts disagree."],
  ["recover","Use either receipt. Retry if both are missing."],
  ["stop","Keep the first reply and skip a retry."]
]);
const options=(id,entries)=>$(id).replaceChildren(...entries.map(([key,label])=>new Option(label,key)));
function fields(pairs){
  const dl=node("dl");
  for(const [key,v] of pairs) dl.append(node("dt",key),node("dd",v??"None"));
  return dl;
}
function show(heading,...items){
  $("title").textContent=heading;
  $("content").replaceChildren(...items);
  $("details").showModal();
}
function pair(left,right){
  const box=node("div","","pair");
  for(const [name,data] of [["Original",left],["Fork",right]]){
    if(data===undefined) continue;
    const group=node("div");
    group.append(node("h3",name),node("pre",data===null?"No matching operation":pretty(data)));
    box.append(group);
  }
  return box;
}
let base, original, result, selected, differences=false, busy=false, locked=false;
const branch=()=>result?.branch;
const text=(id,v)=>$(id).textContent=v;
function notice(msg="",error=false){
  text("message",msg);
  $("message").className=error?"error":"";
}
function enable(){
  for(const id of ["agent","fault","stock","run","checkpoint","policy","fork"]) $(id).disabled=busy||locked;
  for(const id of ["scenario","file","open"]) $(id).disabled=busy;
  $("save").disabled=busy||locked||!result;
}
async function work(task){
  if(busy) return;
  busy=true;
  enable();
  notice("Preparing results…");
  try{await task()}
  catch(e){notice(e instanceof TypeError ? "Unsupported file or workspace connection. Check the case and try again." : e.message || "Unable to load this case.",true)}
  finally{busy=false;enable()}
}
function clear(){
  original=result=selected=null;
  $("results").hidden=$("branch-controls").hidden=$("raw").hidden=true;
  for(const id of ["fields","timeline","lanes","proof"]) $(id).replaceChildren();
  text("context","Simulation setup");
  text("headline","Ready to run");
  text("story","Run the configured case, then select an event to inspect the agent’s decision.");
  text("event","Select an event after the run.");
  notice();
  enable();
}
function setup(){
  const first=base.orders[0];
  text("description",descriptions.get($("agent").value)??"Use the registered policy for the first order.");
  const count=api.local?$("stock").value:base.service.state[first.item];
  $("setup").replaceChildren(...fields([
    ["Orders",base.orders.length],["Initial stock",count+" × "+first.item],
    ["Write",base.write],["Lookup",base.read]
  ]).children);
}
function configure(name,input,readOnly=false){
  locked=readOnly;
  base=structuredClone(input);
  const names=Object.keys(api.presets);
  if(!names.includes(name)) names.push(name);
  options("scenario",names.map(n=>[n,n]));
  $("scenario").value=name;
  const first=base.orders[0];
  const policies=new Set([...api.policies,first.policy]);
  options("agent",[...policies].map(p=>[p,title(p)]));
  $("agent").value=first.policy;
  $("fault").value=base.fault?.kind??"normal";
  text("stock-label","Starting stock · "+first.item);
  $("inventory").hidden=!api.local;
  $("stock").value=base.service.state[first.item];
  clear();
  setup();
}
function config(){
  const c=structuredClone(base), first=c.orders[0], kind=$("fault").value;
  first.policy=$("agent").value;
  if(api.local){
    if(!$("stock").checkValidity()) throw Error("Enter a positive whole number for stock.");
    c.service.state[first.item]=$("stock").valueAsNumber;
  }
  if(kind==="normal") c.fault=null;
  else if(kind!==c.fault?.kind){
    c.fault={kind,operation:kind==="lost_reply"?c.write:c.read,attempt:1};
  }
  return c;
}
function checkpoints(point,policy){
  const points=[];
  for(const order of original.case.orders){
    points.push([order.key+":sent",order.key+" · After send"],[order.key+":checked",order.key+" · After lookup"]);
  }
  options("checkpoint",points);
  $("checkpoint").value=point??points[1][0];
  const policies=new Set(api.policies);
  if(policy) policies.add(policy);
  options("policy",[...policies].map(p=>[p,title(p)]));
  $("policy").value=policy??"recover";
  $("branch-controls").hidden=false;
  replacement();
}
function replacement(){
  text("replacement",descriptions.get($("policy").value)??"Use the registered policy at this checkpoint.");
}
async function run(example=false){
  clear();
  original=await api.run(config());
  checkpoints();
  if(example) return fork();
  render();
  notice("Simulation complete. Choose a checkpoint to test another policy.");
}
async function fork(){
  result=await api.fork(original,$("checkpoint").value,$("policy").value);
  render();
  notice();
  if(matchMedia("(max-width: 1000px)").matches) $("headline").scrollIntoView({block:"nearest"});
}
function outcome(r){
  const status=node("span","","status "+r.verdict);
  if(r=== (branch()??original)) status.id="verdict";
  status.append(icon(["pass","fail"].includes(r.verdict)?r.verdict:"alert"),title(r.verdict));
  return status;
}
function lane(name,r){
  const row=node("div","","lane");
  const key=r.case.orders[original.checkpoints[$("checkpoint").value].agent.index];
  const n=r.ledger.length;
  row.append(node("b",name),node("span",title(key.policy)),node("span",n+" commit"+(n===1?"":"s")),outcome(r));
  return row;
}
function render(){
  const after=branch(), target=after??original, n=original.case.orders.length;
  const point=$("checkpoint").value;
  text("context",$("scenario").value+"   /   "+n+" order"+(n===1?"":"s")+"   /   "+$("fault").selectedOptions[0].text);
  let headline,story;
  if(target.verdict==="stopped"){
    headline="Recorded input changed";
    story="Replay stopped before using a response. Changed fields include "+target.mismatches.join(", ")+".";
  }else if(target.verdict==="inconclusive"){
    headline="The selected fault never fired";
    story="The run did not reach the configured attempt.";
  }else if(after && original.ledger.length>n && target.verdict==="pass"){
    headline="The fork prevents a duplicate";
    story="The original committed "+original.ledger.length+" writes for "+n+(n===1?" order.":" orders.")+" The fork keeps one matching receipt per order.";
  }else if(target.verdict==="pass"){
    headline="Each order has one matching receipt";
    story="The final inventory and the ledger match the requested quantities.";
  }else if(target.ledger.length>n){
    headline="An order was processed twice";
    story="The service committed "+target.ledger.length+" writes for "+n+(n===1?" order.":" orders.")+" Inspect the retry and compare receipt IDs.";
  }else{
    headline="The receipts and orders disagree";
    story="Check for a missing receipt or an unexpected debit in the service ledger.";
  }
  text("headline",headline);
  text("story",story);
  text("compare-heading",result?"Version comparison":"Run outcome");
  text("ledger",result?"Compare ledgers":"View ledger");
  $("lanes").replaceChildren(lane("Original",original));
  if(after) $("lanes").append(lane("Fork",after));
  const proof=$("proof");
  proof.className="";
  if(locked) text("proof","View only · Reproduce this shared case locally before relying on the result.");
  else if(result){
    text("proof",result.comparison.matches_fresh?"Fork matches a fresh run":"Fresh run mismatch");
    if(result.comparison.matches_fresh) proof.className="check";
    proof.append(node("code",point));
  }else text("proof","Choose a checkpoint and fork to compare a change.");
  $("filters").hidden=!result;
  $("results").hidden=false;
  differences=false;
  const key=original.checkpoints[point].agent.order.key;
  selected=key+(point.endsWith(":checked")?":lookup":":send");
  timeline();
  enable();
}
function operation(r,id){
  return r.operations.find(op=>op.id===id)??null;
}
function summary(op){
  if(!op) return "—";
  if(op.kind==="decide") return title(op.decision);
  if(op.kind==="summary") return op.mismatches.length?"Stopped":"Played";
  if(op.reply?.status==="timeout") return "Timeout";
  return op.receipt||"Missing";
}
function timeline(){
  $("all").setAttribute("aria-pressed",!differences);
  $("changed").setAttribute("aria-pressed",differences);
  const after=branch();
  const rows=(result?.comparison.alignment??original.operations).filter(r=>!differences||r.status!=="same");
  text("count",rows.length);
  const list=$("timeline");
  list.replaceChildren();
  const line=node("div","","row labels");
  line.append(node("span","#"),node("span","Operation"),node("span","Original"));
  if(after)line.append(node("span","Fork"),node("span","Change"));
  list.className=after?"split":"single";
  list.append(line);
  if(!rows.length) list.append(node("p","These operations match. Select All to review the run."));
  const labels={same:"Same",changed:"Changed",parent_only:"Removed",branch_only:"Added"};
  for(const {id,status} of rows){
    const a=operation(original,id), b=after&&operation(after,id), op=a||b;
    const index=(a?original:after).operations.indexOf(op)+1;
    const button=node("button","","row "+(status??""));
    button.dataset.operation=id;
    button.append(node("span",index,"step"),node("code",id),node("span",summary(a)));
    if(after)button.append(node("span",summary(b)),node("span",labels[status],"change"));
    button.onclick=()=>{
      inspect(id);
      if(matchMedia("(max-width: 1000px)").matches) $("inspection").scrollIntoView({block:"nearest"});
    };
    list.append(button);
  }
  inspect(rows.some(r=>r.id===selected)?selected:rows[0]?.id);
}
function inspect(id){
  selected=id;
  for(const button of $("timeline").querySelectorAll("button")){
    button.setAttribute("aria-pressed",button.dataset.operation===id);
  }
  $("fields").replaceChildren();
  $("raw").hidden=!id;
  if(!id){text("event","No event selected.");return}
  const left=operation(original,id),right=branch()&&operation(branch(),id);
  const op=left||right;
  text("event",id);
  const facts=[["Stage",stages[op.kind]],["Order",op.key]];
  if(op.tool) facts.push(["Tool",op.tool]);
  if(op.kind==="decide") facts.push(["First receipt",op.first],["Lookup",op.lookup]);
  facts.push(["Original",left?summary(left):"Absent"]);
  if(branch())facts.push(["Fork",right?summary(right):"Absent"]);
  $("fields").append(fields(facts));
  if(op.kind==="lookup"||op.kind==="send"){
    const point=op.key+(op.kind==="lookup"?":checked":":sent");
    if(point!==$("checkpoint").value&&!locked){
      const btn=node("button","Use this checkpoint →","bare");
      btn.onclick=()=>{
        $("checkpoint").value=point;
        updateFork();
        $("policy").focus();
      };
      $("fields").append(btn);
    }
  }
}
function updateFork(){
  result=null;
  replacement();
  render();
  notice("Fork again to compare the new selection.");
}
function configureService(name){
  configure(name,api.presets[name]);
}
function save(){
  if(!result||locked) return;
  const a=node("a");
  a.download="trial.local.json";
  a.href=URL.createObjectURL(new Blob([JSON.stringify(result)],{type:"application/json"}));
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  notice("Regression exported. Open the file in another workspace to compare both versions.");
}
async function open(file){
  if(file.size>16*1024*1024) throw Error("Open a regression file up to 16 MiB.");
  let data;
  try{data=JSON.parse(await file.text())}
  catch{throw Error("Choose a valid Winnilab regression JSON file.")}
  const checked=await api.verify(data);
  const c=checked.parent.case;
  const name=Object.keys(api.presets).find(n=>{
    const p=api.presets[n];
    return p.read===c.read && p.write===c.write && p.orders.length===c.orders.length &&
      p.orders.every((order,index)=>order.key===c.orders[index].key && order.item===c.orders[index].item);
  });
  configure(api.readOnly?"Shared case":name??"Shared case",c,api.readOnly);
  result=checked;
  original=checked.parent;
  checkpoints(checked.checkpoint,checked.policy);
  render();
  notice(locked?"View only. Check this custom regression with the local CLI. Choose another service to start a new run.":
    "Reopened both versions. "+(api.local?"Local replay matched.":"Matches the saved simulations."));
}
$("raw").onclick=()=>show(selected,pair(operation(original,selected),branch()?operation(branch(),selected):undefined));
$("snapshot").onclick=()=>show($("checkpoint").value,node("p","Saved agent and service state before the replacement policy runs."),
  node("pre",pretty(original.checkpoints[$("checkpoint").value])));
$("ledger").onclick=()=>{
  const end=r=>({stock:r.state,receipts:r.receipts,ledger:r.ledger});
  show("Final inventory and ledger",pair(end(original),branch()?end(branch()):undefined));
};
$("guide").onclick=()=>show("Share a comparison",
  node("p","Choose Fork & compare and save the regression. Share the JSON file with a teammate. They can use Open case to inspect the original and fork without writing code."),
  node("p","The file includes service inputs, tool replies and agent memory. Review it before sharing. Use synthetic data only."),
  node("h3","Verify from a Winnilab checkout"),
  node("pre","python -m pip install . ./labs/bring\nwinnilab-ide verify trial.local.json\nwinnilab-ide check trial.local.json"),
  node("p","Use the same registered policy for custom runs. Verify checks reproducibility. Check also tests the fork’s outcome."));
$("connect").onclick=()=>show("Connect a local policy",
  node("p","From a Winnilab checkout with Python 3.13, use a trusted Python function that accepts a decision view and returns retry, recover or stop."),
  node("pre","python -m pip install . ./labs/bring\nwinnilab-ide serve --agent my_agent:decide"),
  node("p","Replace my_agent:decide with your module and function. Open the local address, choose Connected and run the simulation. A shared file never loads Python code."));
$("close").onclick=()=>$("details").close();
$("scenario").onchange=()=>configureService($("scenario").value);
$("agent").onchange=$("fault").onchange=$("stock").oninput=()=>{clear();setup()};
$("checkpoint").onchange=$("policy").onchange=updateFork;
$("run").onclick=()=>work(()=>run());
$("fork").onclick=()=>work(fork);
$("all").onclick=()=>{differences=false;timeline()};
$("changed").onclick=()=>{differences=true;timeline()};
$("save").onclick=save;
$("open").onclick=()=>$("file").click();
$("file").onchange=()=>{
  const file=$("file").files[0];
  $("file").value="";
  if(file) work(()=>open(file));
};
text("mode",api.local?"Local Python engine":"Offline preview");
text("scope",api.local?"Run a local inventory simulation. Registered policies execute in Python.":"Explore 216 saved forks. Use the local engine for custom agents and stock levels.");
configureService("Camera rental");
work(()=>run(true));
})();
