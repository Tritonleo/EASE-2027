const fs = require("node:fs"), path = require("node:path")
const ts = require(path.resolve(process.argv[2],"node_modules/next-ts"))
if (ts.version !== "4.4.4") throw Error("need ts 4.4.4")
const printer = ts.createPrinter({removeComments:true,newLine:ts.NewLineKind.LineFeed})
const data = JSON.parse(fs.readFileSync(0,"utf8"))
const all = {}
for (const [id,txt] of Object.entries(data)) {
  const src = ts.createSourceFile(id,txt,ts.ScriptTarget.Latest,true)
  if (src.parseDiagnostics.length) throw Error(id)
  const items = []
  const show = n=>printer.printNode(ts.EmitHint.Unspecified,n,src).replace(/\s+/g," ").trim()
  function walk(n) {
    if (ts.isCatchClause(n)) {
      const scope = []
      for(let p=n.parent;p && scope.length<3;p=p.parent) {
        if (p.name && (ts.isFunctionLike(p)||ts.isVariableDeclaration(p)||ts.isPropertyAssignment(p)||
             ts.isPropertyDeclaration(p)||ts.isClassDeclaration(p))) scope.push(show(p.name))
      }
      items.push({line:src.getLineAndCharacterOfPosition(n.getStart(src)).line+1,
        scope:scope.reverse().join("."),attempt:show(n.parent.tryBlock),handler:show(n)})
    }
    ts.forEachChild(n,walk)
  }
  walk(src)
  all[id]=items
}
process.stdout.write(JSON.stringify(all))
