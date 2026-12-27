// Experimental code runs on strings only. Do not use original executable project configs.
'use strict';
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const crypto = require('node:crypto'), os = require('node:os'), cp = require('node:child_process');
const cache = path.resolve(process.argv[2]);
const load = require('node:module').createRequire(path.join(cache,'package.json'));
const hash = (s,algo='sha256')=>crypto.createHash(algo).update(s).digest('hex');
const oid = s=>hash('blob '+Buffer.byteLength(s)+'\0'+s,'sha1');
function alias(v){assert(/^\d+\.\d+\.\d+$/.test(v));return 'fmt-'+v.replaceAll('.','-');}
function only(a,b){
  let i=0;
  for(let j=0;j<b.length;j++){
    if(a[i]===b[j])i++;else if(b[j]!==',')return false;
  }
  return i===a.length && b.length>i;
}
function cli(version,options,items,parser){
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'study-v5-'));
  try{
    const root=path.join(cache,'node_modules',alias(version));
    const bin=path.join(root,JSON.parse(fs.readFileSync(path.join(root,'package.json'))).bin);
    fs.writeFileSync(path.join(dir,'options.json'),JSON.stringify(options));
    fs.writeFileSync(path.join(dir,'ignore.txt'),'');
    const names=items.map((x,i)=>{
      assert(/^\.(js|jsx|ts|tsx)$/.test(x.suffix));
      const n='test'+i+x.suffix;
      fs.writeFileSync(path.join(dir,n),x.text);return n;
    });
    const env={HOME:dir,USERPROFILE:dir,NO_COLOR:'1'};
    for(const key of ['SystemRoot','WINDIR','PATH','TEMP','TMP'])if(process.env[key])env[key]=process.env[key];
    const p=cp.spawnSync(process.execPath,[bin,'--list-different','--no-editorconfig','--config','options.json',
                    '--ignore-path','ignore.txt','--parser',parser,...names],{cwd:dir,encoding:'utf8',timeout:90000,env});
    if(![0,1].includes(p.status))throw Error('CLI exit '+p.status+' '+String(p.stderr).slice(-200));
    const changed=p.stdout.trim().split(/\r?\n/).filter(Boolean);
    assert.equal(changed.length>0,p.status===1);
    assert(changed.every(n=>names.includes(n)));
    return items.map((x,i)=>({index:x.index,changed:Number(changed.includes(names[i]))}));
  } finally {
    assert.equal(path.dirname(path.resolve(dir)),path.resolve(os.tmpdir()));
    assert(path.basename(dir).startsWith('study-v5-'));
    for(const file of fs.readdirSync(dir))fs.unlinkSync(path.join(dir,file));
    fs.rmdirSync(dir);
  }
}
async function test(input){
  const {id,old, new:next,before,after,inputs}=input;
  const a=load(alias(old)),b=load(alias(next));
  assert.equal(a.version,old);assert.equal(b.version,next);
  const def={...after};delete def.trailingComma;
  const rows=[],checks=[];
  for(const [name,text] of inputs){
    const parser=/\.tsx?$/i.test(name)?'typescript':'babel';
    if(process.argv[4]==='extra'){
      const x={id,path:name,old_es5:'',old_all:'',new_all:'',extra_error:''};
      try{
        x.old_es5=oid(await a.format(text,{...before,trailingComma:'es5',parser}));
        x.old_all=oid(await a.format(text,{...before,trailingComma:'all',parser}));
        x.new_all=oid(await b.format(text,{...after,trailingComma:'all',parser}));
      }catch(e){x.extra_error=e.name||'Error';}
      rows.push(x);continue;
    }
    const r={id,path:name,source:oid(text),old:'',pin:'',drop:'',actual:'',only_commas:'',error:'',
             cli_old:'',cli_new:''};
    try{
      const base=await a.format(text,{...before,parser});
      const pin=await b.format(text,{...after,trailingComma:'es5',parser});
      const drop=await b.format(text,{...def,parser});
      const real=await b.format(text,{...after,parser});
      Object.assign(r,{old:oid(base),pin:oid(pin),drop:oid(drop),actual:oid(real),
                       only_commas:Number(only(pin,drop))});
      if(!('trailingComma' in before)&&!('trailingComma' in after)){
        assert.equal(real,drop);
        checks.push({index:rows.length,parser,text,suffix:path.extname(name).toLowerCase()});
      }
    }catch(e){if(e.code==='ERR_ASSERTION')throw e;r.error=e.name||'Error';}
    rows.push(r);
  }
  for(const parser of ['babel','typescript']){
    const batch=checks.filter(x=>x.parser===parser);
    if(!batch.length)continue;
    for(const [version,options,key] of [[old,before,'cli_old'],[next,after,'cli_new']]){
      for(const {index,changed} of cli(version,options,batch,parser))rows[index][key]=changed;
    }
  }
  return rows;
}
async function main(){
  const data=[];
  for(const file of fs.readdirSync(cache).filter(x=>/^M\d\d-\d\d\.json$/.test(x)).sort()){
    const input=JSON.parse(fs.readFileSync(path.join(cache,file),'utf8'));
    const rows=await test(input);
    data.push(...rows);
    console.log(input.id,rows.length,rows.filter(x=>x.error).length);
  }
  fs.writeFileSync(process.argv[3],JSON.stringify(data)+'\n');
}
main().catch(e=>{console.error(e);process.exitCode=1;});
