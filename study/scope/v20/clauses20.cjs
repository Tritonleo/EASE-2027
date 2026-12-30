// Parse only. Match by order for screening, then review the surrounding function by hand.
const fs = require('fs'), ts = require(require('path').resolve(process.argv[2]));
if (ts.version !== '4.9.4') throw Error(ts.version);
const printer = ts.createPrinter({ removeComments: true });
const results = [];
for (const [path, file] of JSON.parse(fs.readFileSync(0, 'utf8'))) {
  const src = fs.readFileSync(file,'utf8');
  const tree = ts.createSourceFile(path,src,ts.ScriptTarget.Latest,true);
  const items = [];
  function visit(n) {
    if (ts.isCatchClause(n)) {
      const start = n.getStart(tree), end = n.end;
      const v = n.variableDeclaration;
      let p = n.parent;
      while(p && !ts.isFunctionLike(p)) p = p.parent;
      const clause = printer.printNode(ts.EmitHint.Unspecified,n,tree);
      const out = ts.transpileModule('try {} ' + clause, {
        compilerOptions: {target:ts.ScriptTarget.ES2020, removeComments:true}
      }).outputText;
      items.push({line:tree.getLineAndCharacterOfPosition(start).line+1,
        scope:p?.name?.getText(tree) || '', binding:v?.type?.getText(tree) ||
          (v && ts.isIdentifier(v.name)?'bare':'other'), start,end, bind:v?.name?.end,
        clause, out, text:src.slice(start,end)});
    }
    ts.forEachChild(n,visit);
  }
  visit(tree);
  results.push({errors:tree.parseDiagnostics.length,items});
}
process.stdout.write(JSON.stringify(results));
