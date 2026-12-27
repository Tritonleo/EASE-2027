// No project code, executable configurations or downloaded plugins.
'use strict';
const path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict');
const cache=path.resolve(process.argv[2]);
const load=require('node:module').createRequire(path.join(cache,'package.json'));
function engine(v){
  assert(/^\d+\.\d+\.\d+$/.test(v));
  const fmt=load('fmt-'+v.replaceAll('.','-'));
  assert.equal(v,fmt.version);return fmt;
}
function oid(text){
  return require('node:crypto').createHash('sha1').update('blob '+Buffer.byteLength(text)+'\0'+text).digest('hex');
}
function commas(a,b){
  let j=0;
  for(let i=0;i<b.length;i++){
    if(a[j]===b[i])j++;else if(b[i]!==',')return 0;
  }
  return j===a.length && b.length>j ? b.length-j : 0;
}
async function run(){
 const rows=[];
 for(const k of process.argv.slice(4)){
   assert(/^N[0-9]{2}$/.test(k));
   const packet=JSON.parse(fs.readFileSync(path.join(cache,k+'.json'),'utf8'));
   assert.equal(k,packet.id);
   const {before,after,old,new:modern,inputs}=packet;
   const a=engine(old),b=engine(modern);
   for(const [file,text] of inputs){
     const parser=/\.tsx?$/i.test(file)?'typescript':'babel';
     const row={id:k,path:file,original:oid(text),old_def:'',old_es5:'',old_all:'',old_actual:'',
           new_def:'',new_es5:'',new_all:'',new_actual:'',commas:'',error:''};
     try{
       for(const [name,tool,config] of [['old',a,before],['new',b,after]]){
         const def={...config,parser};delete def.trailingComma;
         const pin=await tool.format(text,{...def,trailingComma:'es5'});
         const all=await tool.format(text,{...def,trailingComma:'all'});
         row[name+'_def']=oid(await tool.format(text,def));
         row[name+'_es5']=oid(pin);
         row[name+'_all']=oid(all);
         row[name+'_actual']=oid(await tool.format(text,{...config,parser}));
         if(name==='new')row.commas=commas(pin,all);
       }
     }catch(e){row.error=e.name||'error';}
     rows.push(row);
   }
   console.log(k,inputs.length);
 }
 fs.writeFileSync(process.argv[3],JSON.stringify(rows)+'\n');
}
run().catch(e=>{console.error(e);process.exitCode=1});
