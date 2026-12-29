/* Screening only. Compile the actual source and a one-clause substitute without executing either. */
const fs = require("fs"), path = require("path"), crypto = require("crypto")
const jobs = JSON.parse(fs.readFileSync(0, "utf8"))
function check(x) {
  if (!/^4\.4\.[234]$/.test(x.ts)) throw Error("version")
  const alias = x.ts === "4.4.4" ? "next-ts" : "ts" + x.ts.replaceAll(".", "")
  const ts = require(path.resolve(process.argv[2], "node_modules", alias))
  if (ts.version !== x.ts) throw Error("typescript")
  function find(p, text, line) {
    const src = ts.createSourceFile(p, text, ts.ScriptTarget.Latest, true)
    const hits = []
    function visit(n) {
      if (ts.isCatchClause(n) && src.getLineAndCharacterOfPosition(n.getStart(src)).line + 1 === +line)
        hits.push(n)
      ts.forEachChild(n, visit)
    }
    visit(src)
    if (hits.length !== 1 || src.parseDiagnostics.length) throw Error("ambiguous or malformed")
    return hits[0]
  }
  const before = find(x.old_path, x.before, x.old_line)
  const after = find(x.new_path, x.after, x.new_line)
  const v = before.variableDeclaration
  if (!v || v.type || !ts.isIdentifier(v.name)) throw Error("binding")
  const restored = x.before.slice(before.getStart(),v.name.end) + ": any" + x.before.slice(v.name.end,before.end)
  const alt = x.after.slice(0,after.getStart()) + restored + x.after.slice(after.end)
  function compile(text) {
    const r = ts.transpileModule(text,{fileName:x.new_path,reportDiagnostics:true,
      compilerOptions:{target:ts.ScriptTarget.ES2019,module:ts.ModuleKind.CommonJS,removeComments:true,
                       jsx:ts.JsxEmit.React,newLine:ts.NewLineKind.LineFeed}})
    if (r.diagnostics.length) throw Error("transpile")
    return crypto.createHash("sha256").update(r.outputText).digest("hex")
  }
  return {A:compile(x.after),S:compile(alt),old:before.getText(),current:after.getText()}
}
process.stdout.write(JSON.stringify(jobs.map(check)))
