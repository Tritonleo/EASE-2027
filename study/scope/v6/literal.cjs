// Only accept a bare CommonJS assignment to a flat object. Never evaluate the input.
'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const get=require('node:module').createRequire(path.resolve(process.argv[2],'package.json'));
const parser=get('@babel/parser');
function parse(source){
  const p=parser.parse(source,{sourceType:'script',createParenthesizedExpressions:true}).program;
  if(p.body.length!==1||p.directives.length||p.interpreter)return null;
  const s=p.body[0],e=s.expression;
  if(s.type!=='ExpressionStatement'||e.type!=='AssignmentExpression'||e.operator!=='=')return null;
  const left=e.left;
  if(left.type!=='MemberExpression'||left.computed||left.object.type!=='Identifier'||left.object.name!=='module'||
    left.property.type!=='Identifier'||left.property.name!=='exports'||e.right.type!=='ObjectExpression')return null;
  const out=Object.create(null);
  for(const prop of e.right.properties){
    if(prop.type!=='ObjectProperty'||prop.computed||prop.shorthand||prop.method)return null;
    const k=prop.key.type==='Identifier'?prop.key.name:prop.key.type==='StringLiteral'?prop.key.value:null;
    if(!k||['__proto__','constructor','prototype'].includes(k)||Object.hasOwn(out,k))return null;
    const v=prop.value;
    if(!['StringLiteral','BooleanLiteral'].includes(v.type)&&!(v.type==='NumericLiteral'&&
                 Number.isSafeInteger(v.value)&&v.value>=0))return null;
    out[k]=v.value;
  }
  return out;
}
function checked(s){try{return parse(s);}catch(e){return null;}}
if(process.argv[3]==='test'){
  assert.deepEqual({...checked('/* test */ module.exports = {"semi": true, printWidth:100, trailingComma:"es5",}')},
                   {semi:true,printWidth:100,trailingComma:'es5'});
  for(const data of ['{semi:compute()}','{semi:true,semi:false}','{...a}','{[x]:true}','{__proto__:false}',
                     '{semi: 1+2}', '{semi:{}}','{f(){}}','{trailingComma:someValue}','{semi}','{};f()']){
    assert.equal(checked('module.exports='+data),null);
  }
  for(const data of ['require("unknown");module.exports={}','export default {}','module["exports"]={}'])
    assert.equal(checked(data),null);
  console.log('literal parser checks passed');
}else{
  process.stdout.write(JSON.stringify(checked(fs.readFileSync(0,'utf8'))));
}
