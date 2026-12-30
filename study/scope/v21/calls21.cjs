// Report syntactic uses of the four imported helper functions. No eval or resolution of user code.
const ts=require(require('path').resolve(process.argv[2]));
const files=JSON.parse(require('fs').readFileSync(0,'utf8')), results=[];
const functions=new Set(['fetchJSON','fetchPOST','fetchDELETE','fetchHTML']);
for(const {repo,blob,path,source} of files){
  const tree=ts.createSourceFile(path,source,ts.ScriptTarget.Latest,true);
  const names=new Map(),namespace=new Set();
  const refs=[];
  for(const n of tree.statements){
    if(!n.moduleSpecifier || !/^chums-ducks(\/|$)/.test(n.moduleSpecifier.text))continue;
    if(!ts.isImportDeclaration(n)){ refs.push('other');continue; }
    const imports=n.importClause?.namedBindings;
    if(!imports) continue;
    if(ts.isNamespaceImport(imports))namespace.add(imports.name.text);
    else for(const item of imports.elements){
      const name=(item.propertyName||item.name).text;
      if(functions.has(name))names.set(item.name.text,name);
    }
  }
  function visit(n){
    if(ts.isCallExpression(n)){
      const e=n.expression;
      let entry=ts.isIdentifier(e)?names.get(e.text):undefined;
      if(ts.isPropertyAccessExpression(e)&&namespace.has(e.expression.getText(tree))&&functions.has(e.name.text))entry=e.name.text;
      if(entry){
        const arg=n.arguments[entry==='fetchPOST'?2:1];
        const options=!arg?'none':!ts.isObjectLiteralExpression(arg)?'indirect':
          arg.properties.some(p=>p.name&&['signal',"'signal'",'"signal"'].includes(p.name.getText(tree)))?'signal':
          arg.properties.some(p=>ts.isSpreadAssignment(p)||ts.isComputedPropertyName(p.name))?'spread':'fixed';
        results.push({repo,blob,path,line:tree.getLineAndCharacterOfPosition(n.getStart()).line+1,
          entry,options,errors:tree.parseDiagnostics.length});
      }
    }
    ts.forEachChild(n,visit);
  }
  visit(tree);
}
process.stdout.write(JSON.stringify(results));
