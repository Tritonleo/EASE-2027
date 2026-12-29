"use strict"
// One private loopback listener per caller. The SDK reads its normal BACKEND_URL.
const http = require("node:http")
const mode = process.argv[2]
if (!["success","timeout"].includes(mode)) throw Error("unknown input")
let requests = 0
const server = http.createServer((req, res) => {
  if (req.socket.remoteAddress !== "127.0.0.1" || req.method !== "POST" || req.url !== "/fixture")
    throw Error("unexpected request")
  let body = ""
  req.on("data", buf => { body += buf })
  req.on("end", () => {
    if (body !== "{}") throw Error("unexpected payload")
    ++requests
    if (mode === "success") {
      res.writeHead(200, {"Content-Type":"application/json"})
      res.end('{"result":200,"type":"fixture"}')
    }
  })
})
server.listen(0, "127.0.0.1", async () => {
  const base = "http://127.0.0.1:" + server.address().port
  process.env.BACKEND_URL = base
  const sdk = require("./lib/legacyapi/apirequests.js")
  const handlers = require("./lib/legacyapi/errorhandler.js")
  const callbacks = []
  handlers.registerErrorHandler({handleError(error, path) { callbacks.push({error,path}) }})
  const start = performance.now()
  try {
    const result = await sdk.postJson("/fixture", {}).then(
      value => ({branch:"fulfilled",value}),
      e => ({branch:"rejected",error:e.name,message:e.message.replace(base,"<loopback>")}))
    const elapsed = performance.now() - start
    if (requests !== 1 || (mode === "timeout" && elapsed < 59500)) throw Error("exposure failed")
    console.log(JSON.stringify({requests, result, callbacks, waitedForTimeout:elapsed >= 59500}))
  } finally {
    server.close()
    server.closeAllConnections()
  }
})
