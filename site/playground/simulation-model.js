// Pure event model shared by the browser and the standalone regression test.
// Input and output use milliseconds relative to the first send.
function retrySimulation() {
  "use strict";
  const format="winnilab-retry/1", limit=604800000;
  const actions=["refund","order","booking","message"];
  const policies=["repeat","stop","check","wait","key"];
  const plus=(a,b)=>Math.round((a+b)*1e6)/1e6;
  function validate(x) {
    const time=n=>Number.isFinite(n)&&n>=0&&n<=limit&&plus(n,0)===n;
    const positive=n=>time(n)&&n>0;
    if(x?.format!==format||!actions.includes(x.action)||!policies.includes(x.policy)||
       !positive(x.timeout)||!time(x.retry)||!time(x.reply)||!time(x.post)||
       !(x.first===null||time(x.first))||x.retry<x.timeout||x.reply<=x.retry||
       x.post<x.retry||x.post>x.reply||!positive(x.deadline)||!positive(x.wait)||
       !positive(x.lifetime)||!positive(x.late)||x.late<=x.reply||
       ![x.deadline,x.wait,x.lifetime,x.late].every(Number.isInteger)||
       !Number.isSafeInteger(x.cents)||(x.action==="refund"?x.cents<1||x.cents>99999999:x.cents!==0))
      throw Error("Check the saved simulation. Use the original file with valid times, action and strategy.");
    const {action,cents,timeout,retry,post,reply,first,deadline,wait,lifetime,late,policy}=x;
    return {format,action,cents,timeout,retry,post,reply,first,deadline,wait,lifetime,late,policy};
  }

  function scenarios(x) {
    return [
      ["Your case",x.first],
      ["First request lost",null],
      ["At timeout",x.timeout],
      ["Long delay",x.late]
    ];
  }

  function run(x,policy=x.policy,first=x.first) {
    // Within a timestamp, settle the original before checking and the retry before its reply.
    const queue=[], events=[];
    let count=0, confirmed=null, lastPost=null;
    const schedule=(at,rank,work)=>queue.push({at,rank,work});
    const record=(at,text,kind)=>events.push({at,text,kind,count,confirmed});
    function post(at,attempt) {
      if(policy==="key"&&lastPost!==null&&at<plus(lastPost,x.lifetime)) {
        record(at,attempt+" reaches the service. The shared ID prevents a duplicate.","blocked");
      } else {
        lastPost=at;
        count++;
        record(at,attempt+" takes effect at the service.","service");
      }
    }
    record(0,"The agent sends the first request.","agent");
    if(first!==null) schedule(first,0,()=>post(first,"The original"));
    schedule(x.timeout,1,()=>record(x.timeout,"Time runs out. The agent has no reply.","agent"));
    if(policy==="stop") {
      schedule(x.timeout,2,()=>record(x.timeout,"The agent flags the case for a person. No retry is sent.","agent"));
    } else {
      const delay=policy==="wait"?x.wait:0;
      const send=plus(x.retry,delay);
      schedule(send,2,()=>{
        if(policy==="check"||policy==="wait") {
          if(count) {
            confirmed=send;
            record(send,"The agent finds a receipt and skips the retry.","reply");
            return;
          }
          record(send,"The agent finds no receipt yet.","agent");
        }
        record(send,policy==="key"?"The agent retries with the same ID.":"The agent sends a new request.","agent");
        const commit=plus(x.post,delay), reply=plus(x.reply,delay);
        schedule(commit,3,()=>post(commit,"The retry"));
        schedule(reply,4,()=>{
          confirmed=reply;
          record(reply,"The agent gets a success reply.","reply");
        });
      });
    }
    while(queue.length) {
      queue.sort((a,b)=>a.at-b.at||a.rank-b.rank);
      queue.shift().work();
    }
    const reason=count>1?"Duplicate":count===0?"No effect":confirmed===null?"No confirmation":
      confirmed>x.deadline?"Late reply":"Pass";
    return {events,count,confirmed,reason,pass:reason==="Pass"};
  }
  function suite(x,policy=x.policy) {
    return scenarios(x).map(([label,first])=>({label,first,...run(x,policy,first)}));
  }
  return {validate,run,suite,policies,actions,format,limit};
}

function regressionFile(spec) {
  const data=JSON.stringify(retrySimulation().validate(spec),null,2);
  return `// Winnilab · Run with node check-retry.cjs [optional path to a saved simulation]
// Checks the model only. No network calls, agent code or live services.
"use strict";
${retrySimulation.toString()}
const saved = ${data};
const model = retrySimulation();
const spec = model.validate(process.argv[2] ? JSON.parse(require("node:fs").readFileSync(process.argv[2],"utf8")) : saved);
for (const result of model.suite(spec)) {
  console.log(spec.policy, result.label, result.reason, "effects", result.count, "confirmation (ms)", result.confirmed);
  if (!result.pass) process.exitCode = 1;
}
`;
}
