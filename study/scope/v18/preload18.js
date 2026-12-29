"use strict"
const {ipcRenderer} = require("electron")
try {
  ipcRenderer.send("v18-done",require("./read18.js")())
} catch(e) {
  ipcRenderer.send("v18-done",{exception:String(e.stack || e)})
}
