"use strict"
const {app, BrowserWindow, ipcMain, session} = require("electron")
const path = require("path"), fs = require("fs")
const out = process.env.V18_OUTPUT
const base = process.env.TEMP
const finish = (result, code=0) => {
  fs.writeFileSync(out, JSON.stringify(result))
  app.exit(code)
}
const fail = e => finish({exception:String(e.stack || e)}, 2)
process.on("uncaughtException", fail)
process.on("unhandledRejection", fail)
app.disableHardwareAcceleration()
app.commandLine.appendSwitch("disable-background-networking")
app.setPath("userData", path.join(base,"profile"))
app.setPath("temp",base)
const mode = process.env.V18_MODE
if (mode === "original") {
  const cli = require(process.env.V18_CLI)
  cli.main(["--require-main",path.join(__dirname,"guard.cjs"),"-r","ts-node/register",
            "--reporter","json","**/*.spec.ts"])
} else {
  let win
  app.whenReady().then(async () => {
    session.defaultSession.webRequest.onBeforeRequest({urls:["http://*/*","https://*/*"]},(d,cb)=>cb({cancel:true}))
    if (mode === "main") {
      finish(require("./read18.js")())
    } else if (mode === "renderer") {
      const received = new Promise(resolve => ipcMain.once("v18-done",(event,res) => resolve(res)))
      win = new BrowserWindow({show:false,webPreferences:{preload:path.join(__dirname,"preload18.js"),
        nodeIntegration:false,contextIsolation:true,enableRemoteModule:true}})
      const [res] = await Promise.all([received,win.loadFile(path.join(__dirname,"local.html"))])
      finish(res, res.exception ? 2 : 0)
    } else throw Error("unsupported condition")
  }).catch(fail)
}
