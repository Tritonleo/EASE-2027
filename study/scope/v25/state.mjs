import assert from 'node:assert/strict';
import process from 'node:process';
import {createRequire} from 'node:module';

for (const scope of ['net','fs.write','child','addons','worker','ffi']) {
  assert.equal(process.permission.has(scope),false);
}
const original = [fetch,AbortController,AbortSignal,Request,Response,Headers];
globalThis.self = globalThis;
const require = createRequire(import.meta.url);
const {createStore,applyMiddleware} = require('redux');
const thunk = require('redux-thunk').default;
const {default:reducer,itemSearchAction} = await import('./src/ducks/item-search/index.js');
const {log} = await import('./adapter.mjs');
[fetch,AbortController,AbortSignal,Request,Response,Headers].forEach((v,i)=>assert.equal(v,original[i]));
const input = process.argv[3];
const events = [];
const inspect = ()=>next=>action=>{
  events.push({type:action.type,error:action.payload?.error?.name||'',clear:!!action.payload?.clearContext});
  return next(action);
};
const store = createStore(reducer,applyMiddleware(thunk,inspect));
const items = ()=>Object.keys(store.getState().list);
await store.dispatch(itemSearchAction('KEEP',undefined,new AbortController().signal));
assert.deepEqual(items(),['KEEP']);
assert.equal(log[0].endpoint,'fulfilled:data');
const ctrl = new AbortController();
const pending = store.dispatch(itemSearchAction('NEXT',undefined,ctrl.signal));
assert.equal(log.length,2);
assert.equal(log[1].signal,ctrl.signal);
assert.equal(log[1].endpoint,undefined);
switch(input) {
  case 'default':ctrl.abort();break;
  case 'string':ctrl.abort('navigation');break;
  case 'object':ctrl.abort({kind:'navigation'});break;
  case 'null':ctrl.abort(null);break;
  case 'success':case 'empty':break;
  default:assert.fail('unknown input');
}
await pending;
assert.equal(events.length,2);
assert.equal(events[0].type,'item-search/load/resolved');
assert(log[1].endpoint);
console.log('V25 '+JSON.stringify({input,library:log[1].endpoint,same:Number(!!log[1].same),
  action:events[1].type,error:events[1].error,before:'KEEP',after:items().join('|'),
  cleared:Number(events[1].clear),loading:Number(store.getState().loading)}));
