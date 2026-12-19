import assert from "node:assert/strict";
const origin = 'https://arielsmoliar.github.io';
const url = 'http://127.0.0.1:8793/api/feedback';
const sample={id:crypto.randomUUID(), scenario:"camera", choice:"unchanged", note:"Synthetic local check"};
async function test(body, status, method="POST", from=origin) {
 const r=await fetch(url,{method, headers:{origin:from,"Content-Type":"application/json"}, body:body?JSON.stringify(body):undefined});
 if(r.status!==status) console.error("Unexpected status", r.status, (await r.clone().text()).slice(0,140));
 assert.equal(r.status,status);
 if (from===origin) assert.equal(r.headers.get('access-control-allow-origin'), origin);
 if (status!==204 && status!==403) assert.deepEqual(await r.json(),{received:status===201});
}
await test(null,204,"OPTIONS");
await test(null,405,"GET");
await test(sample,403,"POST","https://example.invalid");
await test({...sample,extra:"test"},400);
await test({...sample,note:"   "},400);
await test({...sample,choice:"fake"},400);
await test({...sample,note:"a".repeat(1001)},400);
await test(sample,201);
await test(sample,201);
await test({...sample,note:"other"},429);
await test({...sample,note:"a".repeat(9000)},413);
console.log("Passed preflight, write-only access, validation, replay and conflict checks");
