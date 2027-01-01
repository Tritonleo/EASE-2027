'use strict'
const assert=require('node:assert/strict')
const {isDeepStrictEqual:equal}=require('node:util')
for(const op of ['net','fs.write','child','worker','addons','ffi'])assert(!process.permission.has(op))
const {parse,evaluate}=require('./dist/index.js')
const tests=require('./inputs.json')
if(process.argv[2]==='reverse') tests.reverse()
async function run(test){
  const {id,check,expect,query,mode}=test
  const result={id,pass:false,phase:'parse'}
  let tree
  try{tree=mode?parse(query,{mode}):parse(query)}
  catch(e){
    result.error={name:e.name,message:e.message,position:e.position}
    if(check==='syntax')result.pass=equal(result.error,expect)
    if(check==='throw')result.pass=true
    if(check==='if_equal')result.pass=e.message===expect
    if(check==='if_contains')result.pass=e.message.includes(expect)
    return result
  }
  if(test.file==='parse'){
    result.phase='tree'
    if(check==='ok')result.pass=true
    if(check==='snapshot')result.pass=equal(tree,expect)
    if(check.startsWith('if_'))result.unchecked=true
    if(!result.pass)result.value=tree
    return result
  }
  const options=test.options
  if(options.timestamp)options.timestamp=new Date(options.timestamp)
  if(test.stream){
    const data=options.dataset
    options.dataset=(async function*(){for(const x of data)yield x})()
  }
  result.phase='evaluate'
  let actual
  try{
    const value=Object.keys(options).length?await evaluate(tree,options):await evaluate(tree)
    actual=await value.get()
  }catch(e){result.error={name:e.name,message:e.message};return result}
  result.phase='value'
  if(check==='value')result.pass=equal(actual,expect)
  if(check==='time')result.pass=typeof actual==='string'&& Date.parse(actual)>Date.now()-5000
  if(check==='sameTime')result.pass=actual.deep.time===actual.topTime
  if(!result.pass)result.value=actual
  return result
}
async function main(){
  const found=[]
  for(const t of tests)found.push(await run(t))
  console.log(JSON.stringify(found))
}
main()
