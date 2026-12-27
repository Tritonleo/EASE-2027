'use strict';
const path=require('node:path'), fs=require('node:fs'), assert=require('node:assert/strict');
const root=path.resolve(process.argv[2]);
const get=require('node:module').createRequire(path.join(root,'package.json'));
const digest=text=>require('node:crypto').createHash('sha256').update(text).digest('hex');
async function run(){
 const out=[];
 for(const {id,file,version,original,merged,before,after} of JSON.parse(fs.readFileSync(path.join(root,'action-inputs.json'),'utf8'))){
   const engine=get('fmt-'+id.toLowerCase());
   assert.equal(engine.version,version);
   const row={id,file,version,old:digest(original),actual:digest(merged)};
   try{
     const fmt=(src,opts)=>engine.format(src,{...opts,parser:'typescript'});
     row.keep=digest(await fmt(original,before));
     row.drop=digest(await fmt(original,after));
     row.all=digest(await fmt(original,{...after,trailingComma:'all'}));
     row.restore=digest(await fmt(merged,before));
     row.error='';
   }catch(e){row.error=e.name||'exception'}
   out.push(row);
 }
 fs.writeFileSync(process.argv[3],JSON.stringify(out)+'\n');
}
run().catch(e=>{console.error(e);process.exitCode=1});
