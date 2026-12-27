// No client import, config discovery or evaluation. All input programs remain text.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {createRequire} = require('node:module');
const {createHash} = require('node:crypto');
const [directory, stage, dest] = process.argv.slice(2);
const root = path.resolve(directory);
const get = createRequire(path.join(root,'package.json'));
const babel = get('@babel/parser');
const sha = text => createHash('sha256').update(text).digest('hex');
const skip = new Set(['loc','start','end','extra','leadingComments','trailingComments',
    'innerComments','comments','tokens','errors']);
const methods = new Set(['FunctionDeclaration','FunctionExpression','ArrowFunctionExpression',
    'ClassMethod','ClassPrivateMethod','ObjectMethod']);
const calls = new Set(['CallExpression','OptionalCallExpression','NewExpression']);

function extract(text,object=false){
  const tree=babel.parse(text,{sourceType:'unambiguous',plugins:['jsx'],tokens:true});
  const next=new Map();
  const tokens=tree.tokens.filter(t=>!['CommentBlock','CommentLine'].includes(t.type));
  tokens.forEach((t,i)=>next.set(t.end,i+1));
  const sites={};
  function visit(node,key){
    if(!node || typeof node!=='object')return node;
    if(Array.isArray(node))return node.map((x,i)=>visit(x,key+'/'+i));
    const type=node.type;
    let items,kind,closing=')';
    if(methods.has(type)){items=node.params;kind='def'}
    else if(calls.has(type)){items=node.arguments;kind='call'}
    else if(object && type==='ObjectExpression'){items=node.properties;kind='obj';closing='}'}
    if(items?.length){
      const last=items.at(-1),pos=next.get(last.end);
      // An unparenthesized single arrow parameter has no list-closing token.
      const comma=tokens[pos]?.type.label===',';
      const close=tokens[pos+Number(comma)];
      if(last.type!=='RestElement' && close?.type.label===closing && close.end<=node.end){
        sites[kind+'-'+sha(key).slice(0,20)]=Number(comma)
      }
    }
    const result={};
    for(const k of Object.keys(node).sort())if(!skip.has(k))result[k]=visit(node[k],key+'/'+k);
    return result;
  }
  const canonical=JSON.stringify(visit(tree.program,'program'));
  return {hash:sha(text),ast:sha(canonical),sites};
}
async function main(){
  if(stage==='test'){
    const bits=s=>Object.values(extract(s).sites);
    assert.deepEqual(bits('function g(...x) {}'),[]);
    assert.deepEqual(bits('x=>x'),[]);
    assert.deepEqual(bits('g(a /* suffix */,\\n)'.replace('\\n','\n')),[1]);
    assert.deepEqual(bits('g(a,b)'),[0]);
    assert.deepEqual(bits('const x=(a,b,)=>a'),[1]);
    assert.deepEqual(bits('new Item(data,)'),[1]);
    assert.deepEqual(bits('send(inner(x),)'),[1,0]);
    assert.equal(extract('x(a,b)').ast,extract('x(a,b,)').ast);
    assert.notEqual(extract('x(a,b)').ast,extract('x(b,a)').ast);
    console.log('Babel checks passed');return;
  }
  const actual=stage==='merged';
  assert.ok(['base','new','merged'].includes(stage));
  const engine=actual?null:get(stage==='base'?'old-prettier':'new-prettier');
  if(engine)assert.equal(engine.version,stage==='base'?'2.8.8':'3.0.0');
  const inputs=JSON.parse(fs.readFileSync(path.join(root,actual?'merged-data.json':'data.json'),'utf8'));
  const output={};
  for(const {key,text,config} of inputs){
    let record={};output[key]=record;
    for(const mode of actual?['source']:['source','unset','es5','all','none']){
      try{
        let value=text;
        if(mode!=='source'){
          const opts={...config,parser:'babel'};
          if(process.argv[5]==='noembed')opts.embeddedLanguageFormatting='off';
          if(mode==='unset')delete opts.trailingComma;
          else opts.trailingComma=mode;
          value=await engine.format(text,opts);
        }
        record[mode]=extract(value,key.endsWith('-object'));
      }catch(e){
        record[mode]={failure:e.name||'exception'};
      }
    }
  }
  fs.writeFileSync(dest,JSON.stringify(output,null,1)+'\n');
  console.log(stage,inputs.length,'inputs, failures',Object.values(output).flatMap(Object.values).filter(x=>x.failure).length);
}
main().catch(e=>{console.error(e);process.exitCode=1});
