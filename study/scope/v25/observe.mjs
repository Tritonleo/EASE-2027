// Local data only. The only mutations are supplying the browser self alias and cancelling our own signal.
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import process from 'node:process';

const [entry, trial, file] = process.argv.slice(2);
for (const scope of ['net','fs.write','child','addons','worker','ffi']) {
  assert.equal(process.permission.has(scope), false);
}
const originals = [fetch, AbortController, AbortSignal, Request, Response, Headers];
const payload = trial === 'broken' ? '{"ok":' : trial === 'service_error' ? '{"error":"sample"}' : '{"ok":true}';
const url = 'data:application/json,' + encodeURIComponent(payload);
const reasons = {string:'navigation', object:{kind:'navigation'}, null:null, false:false, zero:0,
                 empty:'', error:new Error('sample cancelled'), undefined:undefined};
const ctrl = new AbortController();
const opts = {signal:ctrl.signal};
const after = trial.startsWith('after_');
const key = after ? trial.slice(6) : trial;
const shouldAbort = !['ok','broken','service_error'].includes(key);
function cancel() {
  if (key==='default') ctrl.abort();
  else {
    assert(Object.hasOwn(reasons,key));
    ctrl.abort(reasons[key]);
  }
}
let invoke;
if (entry==='native') invoke=()=>fetch(url,opts);
else {
  assert(['fetchJSON','fetchHTML','fetchPOST','fetchDELETE'].includes(entry));
  if (typeof self==='undefined') globalThis.self=globalThis;
  const mod=await import(pathToFileURL(file).href);
  invoke=entry==='fetchPOST' ? ()=>mod[entry](url,{},opts) : ()=>mod[entry](url,opts);
}
[fetch,AbortController,AbortSignal,Request,Response,Headers].forEach((x,i)=>assert.equal(x,originals[i]));
function describe(x) {
  return {type:x===null?'null':typeof x,error:x instanceof Error,name:x instanceof Error?x.name:'',
          sameReason:ctrl.signal.aborted && Object.is(x,ctrl.signal.reason),
          value:x===undefined?'undefined':x instanceof Error?x.message:JSON.stringify(x)};
}
if (shouldAbort && !after) cancel();
const task=invoke();
if (after) cancel();
assert(task instanceof Promise);
const r=await task.then(async v=>({callback:'fulfilled',out:describe(entry==='native'?await v.text():v)}),
                         v=>({callback:'rejected',out:describe(v)}));
const signal=shouldAbort ? describe(ctrl.signal.reason):null;
console.log('V25 '+JSON.stringify({entry,trial,signal, ...r}));
