"use strict";
const $=id=>document.getElementById(id);
const labels={minutes:"Minutes",adapter:"Adapter lines",production:"App lines",help:"Help (min)",result:"Result"};
const stages={pass:"Pass",fail:"Fail",blocked:"Blocked",inconclusive:"Inconclusive"};
const jobLabels={run:"Run ID",commit:"Commit SHA",test:"Regression SHA-256"};
const jobFormats={run:/^[1-9][0-9]{0,19}$/,commit:/^[a-f0-9]{40}$/,test:/^[a-f0-9]{64}$/};
let record;
function empty(practice){
  return {version:"winnilab-pilot/1",practice,team:practice?"T-0000":"",existing:false,consent:false,
    attempts:practice?[{minutes:6,adapter:0,production:0,help:2,result:"blocked"},
      {minutes:11,adapter:7,production:0,help:0,result:"fail"}]:[],ci:[]};
}
function exact(obj,keys){
  return obj && typeof obj==="object" && !Array.isArray(obj) &&
    Object.keys(obj).length===keys.length && keys.every(key=>Object.hasOwn(obj,key));
}
function error(r){
  if(!exact(r,Object.keys(empty(false))) || r.version!=="winnilab-pilot/1" ||
    !["practice","existing","consent"].every(k=>typeof r[k]==="boolean") ||
    !Array.isArray(r.attempts)||!Array.isArray(r.ci)||r.attempts.length>100||r.ci.length>2)
    return "Choose a pilot worksheet record.";
  if(typeof r.team!=="string" || !/^T-[0-9]{4}$/.test(r.team))return "Enter an assigned code such as T-1234.";
  for(const a of r.attempts){
    if(!exact(a,Object.keys(labels))||typeof a.result!=="string"||!Object.hasOwn(stages,a.result)||
      !["minutes","adapter","production","help"].every(k=>Number.isInteger(a[k])&&a[k]>=0&&a[k]<=100000)||
      !a.minutes||a.help>a.minutes)return "Use whole minutes and lines. Help cannot exceed the attempt duration.";
  }
  if(r.ci.length && !r.attempts.some(a=>["pass","fail"].includes(a.result)))return "Record a ledger result before CI.";
  for(const j of r.ci){
    if(!exact(j,Object.keys(jobLabels))||!Object.keys(jobLabels).every(k=>typeof j[k]==="string" && jobFormats[k].test(j[k])))
      return "Enter a numeric CI run ID, full lowercase commit SHA and regression SHA-256.";
  }
  if(r.ci.length===2){
    const [a,b]=r.ci;
    if(a.run===b.run||a.commit===b.commit)return "Use a different run on a later commit.";
    if(a.test!==b.test)return "Use the same regression file for both runs.";
  }
}
function node(tag,text,cls){
  const el=document.createElement(tag);
  if(text!==undefined)el.textContent=text;
  if(cls)el.className=cls;
  return el;
}
function refresh(){
  const a=record.attempts,index=a.findIndex(r=>["pass","fail"].includes(r.result));
  const sum=(items,key)=>items.reduce((n,r)=>n+(r[key]||0),0);
  const mins=sum(a.slice(0,index+1),"minutes");
  $("time").textContent=index>=0?mins+" min":"Pending";
  $("time").className=index<0?"":mins<=15?"pass":"late";
  $("help").textContent=sum(a,"help")+" min";
  const ok=!error(record);
  const done=index<0?0:ok?record.ci.length+1:1;
  $("status").textContent=record.ci.length && !ok?"Check CI details":
    ["Awaiting first result","Ready to add to CI","Awaiting a later change","Ready for private review"][done];
  ["first","installed","again"].forEach((id,i)=>$(id).classList.toggle("done",i<done));
  $("job").disabled=index<0||record.ci.length>=2;
  $("add").disabled=a.length>=100;
}
function removeRow(key,i){
  const button=node("button","Remove","link remove");
  button.setAttribute("aria-label","Remove "+(key==="ci"?"CI run ":"attempt ")+(i+1));
  button.onclick=()=>{record[key].splice(i,1);render()};
  return button;
}
function edit(){ $("notice").textContent="";refresh() }
function render(){
  const r=record;
  $("notice").textContent="";
  $("team").value=r.team;
  $("team").disabled=r.practice;
  $("consent").disabled=$("existing").disabled=r.practice;
  $("existing").checked=r.existing;
  $("consent").checked=r.consent;
  $("reuse").hidden=!r.practice;
  $("mode").textContent=r.practice?"Practice · Fictional data":"Private · Local only";
  $("context").textContent=r.practice?"Two attempts took 17 minutes. Try adding a second CI run on a later change.":"Log each attempt from installation to the first result, including time spent on blockers.";
  $("privacy").textContent=r.practice?"Practice records are excluded from adoption counts. Start blank to record your own attempt.":"Optional. The file stays on your device. Review its contents before sharing privately with the study organizer.";
  $("attempts").replaceChildren();
  if(!r.attempts.length){
    const tr=node("tr"),td=node("td","No attempts yet. Add one after your first try.","empty");
    td.colSpan=7;tr.append(td);$("attempts").append(tr);
  }
  r.attempts.forEach((a,i)=>{
    const tr=node("tr");
    tr.append(node("th",i+1));
    for(const [key,label] of Object.entries(labels)){
      const td=node("td"),select=key==="result",input=node(select?"select":"input");
      if(select)for(const [value,title] of Object.entries(stages))input.add(new Option(title,value));
      else {input.type="number";input.min=key==="minutes"?1:0;input.max=100000}
      input.value=a[key];
      input.setAttribute("aria-label","Attempt "+(i+1)+" "+label);
      input.oninput=()=>{a[key]=select?input.value:input.valueAsNumber;edit()};
      td.dataset.label=label;td.append(input);tr.append(td);
    }
    const td=node("td");td.append(removeRow("attempts",i));tr.append(td);
    $("attempts").append(tr);
  });
  $("jobs").replaceChildren();
  if(!r.ci.length)$("jobs").append(node("p","No CI runs recorded. Add the first run when your team commits the test.","empty"));
  r.ci.forEach((j,i)=>{
    const box=node("div",undefined,"job"),head=node("div",undefined,"jobhead");
    head.append(node("b",i?"Later change":"First run"),removeRow("ci",i));box.append(head);
    for(const [key,label] of Object.entries(jobLabels)){
      const field=node("label",label),input=node("input");
      input.value=j[key];input.maxLength=key==="commit"?40:key==="run"?20:64;
      input.placeholder=key==="run"?"CI number":input.maxLength+" hexadecimal digits";
      input.oninput=()=>{j[key]=input.value;edit()};field.append(input);box.append(field);
    }
    $("jobs").append(box);
  });
  refresh();
}
$("team").oninput=e=>{record.team=e.target.value;edit()};
for(const key of ["existing","consent"])$(key).onchange=e=>{record[key]=e.target.checked;edit()};
$("add").onclick=()=>{record.attempts.push({minutes:1,adapter:0,production:0,help:0,result:"blocked"});render();
 $("attempts").lastChild.querySelector("input").focus()};
$("job").onclick=()=>{record.ci.push({run:"",commit:"",test:record.ci[0]?.test||""});render();
 $("jobs").lastChild.querySelector("input").focus()};
$("reuse").onclick=()=>{record.ci=["a","b"].map((v,i)=>({run:String(240+i),commit:v.repeat(40),test:"c".repeat(64)}));render()};
function replace(next){
  if(!record.practice && !confirm("Replace this worksheet? Unsaved edits will be lost."))return;
  record=next;render();
}
$("blank").onclick=()=>replace(empty(false));
$("export").onclick=()=>{
  const warning=error(record);
  if(warning){$("notice").textContent=warning;return}
  const a=node("a");
  a.href=URL.createObjectURL(new Blob([JSON.stringify(record,null,2)],{type:"application/json"}));
  a.download=record.practice?"practice.local.json":"pilot.local.json";
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
$("open").onclick=()=>$("file").click();
$("file").onchange=async e=>{
  const file=e.target.files[0];e.target.value="";
  if(!file)return;
  try{
    if(file.size>131072)throw Error();
    const next=JSON.parse(await file.text());
    if(error(next))throw Error();
    replace(next);
  }catch{ $("notice").textContent="Choose a valid worksheet JSON file up to 128 KiB." }
};
record=empty(true);render();
