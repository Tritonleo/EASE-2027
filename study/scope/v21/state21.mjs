// A real local HTTP response initializes the store. Cancel only after request receipt.
import {strict as assert} from 'node:assert';
import {createRequire} from 'node:module';
const require = createRequire(import.meta.url);
const {createStore,applyMiddleware}=require('redux');
const thunk=require('redux-thunk').default;
const original=globalThis.fetch;
const {default:reducer,itemSearchAction} = await import('./src/ducks/item-search/index.js');
assert.equal(globalThis.fetch,original);
const [arm,input]=Deno.args;
const port=Number(location.port);
assert.equal(location.hostname,'127.0.0.1');
const events=[], urls=[];
const inspect=()=>next=>action=>{
  events.push({type:action.type,error:action.payload?.error?.name || '',clear:action.payload?.clearContext||''});
  return next(action);
};
const store=createStore(reducer,applyMiddleware(thunk,inspect));
const items=()=>Object.keys(store.getState().list);
const controller=new AbortController();
const arrived=Promise.withResolvers(), release=Promise.withResolvers();
const cancel=['default','object','string'].includes(input);
const server=Deno.serve({hostname:'127.0.0.1',port,onListen(){}},async req=>{
  const u=new URL(req.url);
  const term=u.searchParams.get('search');
  if (u.pathname!=='/api/search/item/chums/' || req.method!=='GET' || !['KEEP','NEXT'].includes(term))
    return new Response('unexpected',{status:400});
  urls.push(term);
  if(term==='NEXT' && cancel) {arrived.resolve();await release.promise;}
  const result=term==='NEXT'&&input==='empty'?[]:[{ItemCode:term,ItemCodeDesc:'fixture'}];
  return Response.json({result});
});
try {
  await store.dispatch(itemSearchAction('KEEP',undefined,new AbortController().signal));
  assert.deepEqual(items(),['KEEP']);
  const before=items();
  const pending=store.dispatch(itemSearchAction('NEXT',undefined,controller.signal));
  if(cancel){
    await Promise.race([arrived.promise,pending.then(()=>{throw Error('request ended before receipt')})]);
    if(input==='default') controller.abort();
    else if(input==='object') controller.abort({kind:'navigation'});
    else controller.abort('navigation');
  }
  await pending;
  assert.deepEqual(urls,['KEEP','NEXT']);
  assert.equal(events.length,2);
  console.log('V21 '+JSON.stringify({arm,input,engine:Deno.version.deno,received:urls,before,
     seed:events[0].type,action:events[1].type,error:events[1].error,clear:events[1].clear,
     after:items(),loading:store.getState().loading,aborted:controller.signal.aborted}));
} finally {
  release.resolve();
  await server.shutdown();
}
