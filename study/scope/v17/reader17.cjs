"use strict"
const fs = require("node:fs")
const vm = require("node:vm")
const path = require("node:path")
const {createRequire} = require("node:module")
const [mode, file] = process.argv.slice(2)
const entry = path.resolve("lib/utils.js")
const other = vm.createContext({})
const realmError = mode === "vm" ? vm.runInContext("Error", other) : Error

function load() {
  if (mode === "normal") return require(entry)
  if (mode !== "vm") throw Error("unknown realm")
  const mod = { exports: {} }
  const init = vm.compileFunction(fs.readFileSync(entry, "utf8"),
    ["exports", "require", "module", "__filename", "__dirname"],
    {filename:entry, parsingContext:other})
  init.call(mod.exports, mod.exports, createRequire(entry), mod, entry, path.dirname(entry))
  return mod.exports
}
const utils = load()
let probe
try {
  fs.readFileSync(path.join(path.dirname(file), "never-created"))
} catch (e) {
  probe = {code:e.code, host:e instanceof Error, local:e instanceof realmError}
}
if (probe?.code !== "ENOENT") throw Error("missing control")
let result
try {
  const data = utils.read(file)
  result = {branch:"returned", value:data}
} catch (e) {
  result = {branch:"threw", error:e.name, code:e.code || "", host:e instanceof Error,
            local:e instanceof realmError}
}
const state = !fs.existsSync(file) ? "missing" : fs.statSync(file).isDirectory() ? "directory" : "file"
const content = state === "file" ? fs.readFileSync(file, "utf8") : null
console.log(JSON.stringify({probe,result,state,content}))
