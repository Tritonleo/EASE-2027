"use strict"
const {app} = require("electron")
const fs = require("fs"), path = require("path")
const directory = x => fs.realpathSync(x).toLowerCase()
if (directory(app.getPath("temp")) !== directory(process.env.TEMP)) throw Error("unexpected temp path")
if (!directory(app.getPath("userData")).startsWith(directory(process.env.TEMP) + path.sep))
  throw Error("userData is outside this run")
fs.writeFileSync(process.env.V18_GUARD,JSON.stringify({
  electron:process.versions.electron,node:process.versions.node,type:process.type,isolated:true
}))
