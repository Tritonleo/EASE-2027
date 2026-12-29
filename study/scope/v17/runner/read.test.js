const fs = require("node:fs")
const {read} = require("./lib/utils.js")

test("observe the published read entry at the filesystem boundary", () => {
  const file = "./data/config.json"
  let probe
  try {
    fs.readFileSync("./data/absent")
  } catch (e) {
    probe = {code:e.code, local:e instanceof Error}
  }
  expect(probe.code).toBe("ENOENT")
  let result
  try {
    result = {branch:"returned", value:read(file)}
  } catch (e) {
    result = {branch:"threw", error:e.name, code:e.code || "", local:e instanceof Error}
  }
  const content = fs.existsSync(file) ? fs.readFileSync(file, "utf8") : null
  process.stdout.write("RESULT " + JSON.stringify({probe,result,content}) + "\n")
})
