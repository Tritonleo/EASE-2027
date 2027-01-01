import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import process from 'node:process';

const lib = await import(pathToFileURL(process.argv[2]).href);
assert.equal(typeof lib.fetchJSON,'function');
export const log = [];
export function fetchJSON(url,opts) {
  const term = log.length === 0 ? 'KEEP' : 'NEXT';
  assert.equal(url,'/api/search/item/chums/?search='+term);
  assert(opts.signal instanceof AbortSignal);
  assert.equal(opts.signal.aborted,false);
  const result = term==='NEXT' && process.argv[3]==='empty' ? [] : [{ItemCode:term,ItemCodeDesc:'fixture'}];
  const data = 'data:application/json,'+encodeURIComponent(JSON.stringify({result}));
  const record = {term, signal:opts.signal};
  log.push(record);
  const task = lib.fetchJSON(data,opts);
  task.then(x=>{record.endpoint = x===undefined ? 'fulfilled:undefined' : 'fulfilled:data'},
            x=>{record.endpoint = 'rejected:'+(x instanceof Error?x.name:x===null?'null':typeof x);
                record.same = Object.is(x,opts.signal.reason)});
  return task;
}
