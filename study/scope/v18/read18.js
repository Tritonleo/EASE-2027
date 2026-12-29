"use strict"
const path = require("path"), fs = require("fs")
module.exports = () => {
  const lib = process.env.V18_LIB, dir = process.env.V18_DATA
  const utils = require(path.join(lib, "utils.js"))
  const {factory} = require(path.join(lib, "index.js"))
  const probe = {}
  try {
    fs.readFileSync(path.join(dir, "absent-control"))
  } catch(e) {
    Object.assign(probe,{code:e.code,local:e instanceof Error})
  }
  const observations = []
  for (const entry of ["read","factory"]) {
    for (const input of ["missing","valid","invalid","directory"]) {
      const key = entry + "-" + input
      const file = path.join(dir,key+".json")
      if (fs.existsSync(file)) throw Error("nonempty workspace")
      if (input === "directory") fs.mkdirSync(file)
      if (input === "valid") fs.writeFileSync(file,'{"someData":"hey!"}')
      if (input === "invalid") fs.writeFileSync(file,"{")
      let result
      try {
        const value = entry === "read" ? utils.read(file) : factory(file,key)
        result = {branch:"returned", value:entry === "read" ? value :
          {pathMatches:value.file===file, sample:value.has("someData") ? value.get("someData") : null}}
      } catch(e) {
        result = {branch:"threw", error:e.name, code:e.code || "", local:e instanceof Error}
      }
      const state = !fs.existsSync(file) ? "missing" : fs.statSync(file).isDirectory() ? "directory" : "file"
      observations.push({entry,input,result,state,content:state === "file" ? fs.readFileSync(file,"utf8") : null})
    }
  }
  return {electron:process.versions.electron,node:process.versions.node,type:process.type,
          isolated:!!process.contextIsolated,probe,observations}
}
