// Read virtual sources and the pinned compiler's trusted ES5 definitions only.
const fs = require('fs'), path = require('path');
const [root, mode] = process.argv.slice(2);
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const old = require(path.join(root,'node_modules/old-ts'));
const locked={'4.4.2':'ts442','4.4.3':'ts443'};
const next = require(path.join(root,'node_modules',locked[mode]||'next-ts'));
if (old.version!=='4.3.5'||next.version!==(locked[mode]?mode:'4.4.4')) throw Error('compiler drift');
const key='useUnknownInCatchVariables';
function parse(text) {
  const p=next.parseConfigFileTextToJson('tsconfig.json',text);
  if (p.error || !p.config || typeof p.config!=='object') return {error:true};
  const out={}, c=p.config.compilerOptions;
  if ('extends' in p.config) out.extends=p.config.extends;
  if (c!==undefined && (!c||typeof c!=='object'||Array.isArray(c))) return {error:true};
  for (const k of ['strict',key]) {
    if (c && Object.hasOwn(c,k)) out[k]=typeof c[k]==='boolean'?String(c[k]):'invalid';
  }
  return out;
}
const libs=new Map();
function run(ts,strict,value,file) {
  const options={target:ts.ScriptTarget.ES2020, strict, noResolve:true, noLib:true, types:[],
    skipLibCheck:true, noEmit:true, jsx:ts.JsxEmit.Preserve};
  if(value!==null) options[key]=value;
  const name=file.tsx?'sample.tsx':'sample.ts', lib='lib.es5.d.ts';
  const src=ts.createSourceFile(name,file.source,options.target,true);
  const vars=new Map();
  const counts={bare:0,any:0,unknown:0,other:0,noBinding:0};
  function visit(n){
    if(ts.isCatchClause(n)){
      const v=n.variableDeclaration;
      const category=!v?'noBinding':!ts.isIdentifier(v.name)?'other':!v.type?'bare':
        v.type.kind===ts.SyntaxKind.AnyKeyword?'any':
        v.type.kind===ts.SyntaxKind.UnknownKeyword?'unknown':'other';
      counts[category]++;
      if (category==='bare'||category==='unknown') vars.set(v,category);
    }
    ts.forEachChild(n,visit);
  }
  visit(src);
  const result={...counts,syntax:src.parseDiagnostics.length,positions:[],explicit:[]};
  if (result.syntax || (!vars.size && mode!=='controls')) return result;
  if (!libs.has(ts)){
    const full=path.join(path.dirname(ts.getDefaultLibFilePath(options)),lib);
    libs.set(ts,ts.createSourceFile(lib,fs.readFileSync(full,'utf8'),options.target,true));
  }
  const sources=new Map([[name,src],[lib,libs.get(ts)]]);
  const host={getSourceFile:n=>sources.get(n),getDefaultLibFileName:()=>lib,
    writeFile:()=>{throw Error('emit')},getCurrentDirectory:()=>'',getDirectories:()=>[],
    fileExists:n=>sources.has(n),readFile:n=>sources.get(n)?.text,
    getCanonicalFileName:n=>n,useCaseSensitiveFileNames:()=>true,getNewLine:()=>'\n'};
  const program=ts.createProgram([lib,name],options,host);
  const checker=program.getTypeChecker();
  if(mode==='controls') result.types=src.statements.filter(n=>ts.isTryStatement(n)).map(n=>n.catchClause?.variableDeclaration).filter(Boolean).map(v=>checker.typeToString(checker.getTypeAtLocation(v.name)));
  const symbols=new Map([...vars].map(([v,cat])=>[checker.getSymbolAtLocation(v.name),cat]));
  const starts=new Set(program.getSemanticDiagnostics(src)
    .filter(d=>d.code===2571 && d.file===src).map(d=>d.start));
  function locate(n) {
    if (ts.isIdentifier(n) && starts.has(n.getStart(src))) {
      const sym=checker.getSymbolAtLocation(n);
      if (sym && symbols.has(sym)) {
        const p=src.getLineAndCharacterOfPosition(n.getStart(src));
        result[symbols.get(sym)==='bare'?'positions':'explicit'].push((p.line+1)+':'+(p.character+1));
      }
    }
    ts.forEachChild(n,locate);
  }
  if(starts.size)locate(src);
  return result;
}
const matrix={old:[old,null],omit:[next,null],off:[next,false],on:[next,true]};
function measure(f){
  const result={};
  for(const strict of mode==='controls'?[true,false]:[true]) {
    for (const [k,[ts,value]] of Object.entries(matrix)){
      result[(strict?'':'loose_')+k]=run(ts,strict,value,f);
    }
  }
  return result;
}
const output={};
for(const [id,f] of Object.entries(input))output[id]=mode==='parse'?parse(f):measure(f);
process.stdout.write(JSON.stringify(output));
