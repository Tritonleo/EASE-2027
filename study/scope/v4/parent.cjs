// Full parent corpus. Do not give the formatter file paths, later file texts or user-supplied plugins.
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const root=path.resolve(process.argv[2]);
const get=require('node:module').createRequire(path.join(root,'package.json'));
const sha=s=>require('node:crypto').createHash('sha256').update(s).digest('hex');
function inserts(a,b){
  let i=0;
  for(let j=0;j<b.length;j++){
    if(i<a.length && a[i]===b[j])i++;
    else if(b[j]!==',')return false;
  }
  return i===a.length && b.length>i;
}
async function main(){
  let out=[];
  for(const group of JSON.parse(fs.readFileSync(path.join(root,'parent.json'),'utf8'))){
    const {id,settings,versions,inputs}=group;
    const a=get('parent-'+id.toLowerCase()),b=get('fmt-'+id.toLowerCase());
    assert.equal(a.version,versions[0]);assert.equal(b.version,versions[1]);
    for(const [file,code] of inputs){
      const r={id,file,source:sha(code),error:''};
      const parser=/\.tsx?$/.test(file)?'typescript':'babel';
      try{
        const prev=await a.format(code,{...settings[0],parser});
        const alt=await a.format(code,{...settings[0],parser,trailingComma:'all'});
        const pin=await b.format(code,{...settings[1],parser});
        const drop=await b.format(code,{...settings[3],parser});
        Object.assign(r,{old:sha(prev),alt:sha(alt),pin:sha(pin),drop:sha(drop),
          old_only:Number(inserts(prev,alt)),new_only:Number(inserts(pin,drop))});
      }catch(e){r.error=e.name||'Error'}
      out.push(r);
    }
  }
  fs.writeFileSync(process.argv[3],JSON.stringify(out)+'\n');
  console.log('parent:',out.length,'errors:',out.filter(r=>r.error).length);
}
main().catch(e=>{console.error(e);process.exitCode=1});
