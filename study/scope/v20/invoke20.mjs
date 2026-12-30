// Run one real exported entry point in a clean process. No interception of fetch.
import { pathToFileURL } from 'node:url';
import { strict as assert } from 'node:assert';
const [entry, input, file] = process.argv.slice(2);
const original = globalThis.fetch;
const classes = [Response,Request,Headers,AbortController];
const url = 'data:application/json,'+encodeURIComponent(input==='broken' ? '{"ok":' : '{"ok":true}');
const ctrl = new AbortController();
if(input==='string') ctrl.abort('navigation');
else if(input==='object') ctrl.abort({kind:'navigation'});
else if(input==='default') ctrl.abort();
else assert(['ok','broken'].includes(input));
const opts = {signal:ctrl.signal};
let compat = false;
let call;
if(entry==='native') call=()=>fetch(url,opts);
else {
  if (typeof self==='undefined') {globalThis.self=globalThis;compat=true;}
  const mod = await import(pathToFileURL(file).href);
  assert.equal(globalThis.fetch,original);
  for(const [i,c] of [Response,Request,Headers,AbortController].entries()) assert.equal(c,classes[i]);
  assert.equal(typeof mod[entry],'function');
  call=entry==='fetchPOST' ? ()=>mod[entry](url,{},opts) : ()=>mod[entry](url,opts);
}
const result = {entry,input,node:process.version,alias:compat};
function shape(x){
  return {type: x===null?'null':typeof x, error:x instanceof Error,
          name:x instanceof Error ? x.name : '', sameReason:ctrl.signal.aborted && x===ctrl.signal.reason,
          value:x===undefined ? 'undefined' : x instanceof Error?x.message:JSON.stringify(x)};
}
const promise=call();
assert(promise instanceof Promise);
await promise.then(async x=>{
  result.callback='fulfilled';
  result.out=shape(entry==='native'?await x.text():x);
}, e=>{
  result.callback='rejected';
  result.out=shape(e);
});
console.log('V20 '+JSON.stringify(result));
