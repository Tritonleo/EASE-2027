/* Matched sensitivity analysis, no project code, plugins, scripts or installed project packages. */
const fs=require('fs'), path=require('path');
const base=process.argv[2];
const {id,version,files,config,arms}=JSON.parse(fs.readFileSync(0,'utf8'));
const name={'3.7.5':'ts375','4.3.5':'old-ts','4.4.2':'ts442','4.4.3':'ts443',
            '4.4.4':'next-ts','4.5.4':'ts454','4.6.4':'ts464'}[version];
if (!name)throw Error('unsupported version');
const ts=require(path.join(base,'node_modules',name));
if(ts.version!==version)throw Error('version');
const key='useUnknownInCatchVariables';
const parsed=ts.parseConfigFileTextToJson('tsconfig.json',config);
if(parsed.error)throw Error('bad tsconfig');
const c=parsed.config.compilerOptions;
if(c.strict!==true)throw Error('strict not set');
const omitted={...c};
delete omitted[key];
const libDir=path.dirname(ts.getDefaultLibFilePath({}));
const contents=new Map(Object.entries(files).map(([n,v])=>['/repo/'+n,v]));
const libs=fs.readdirSync(libDir).filter(n=>/^lib(\.[\w.]+)?\.d\.ts$/.test(n));
for(const n of libs)contents.set('/lib/'+n,fs.readFileSync(path.join(libDir,n),'utf8'));
const norm=n=>path.posix.resolve('/repo',n);
const roots=Object.keys(files).map(n=>'/repo/'+n);
function measure(arm) {
  const opt=arm==='actual'?c:arm==='omit'?omitted:{...omitted,[key]:arm==='on'};
  const converted=ts.convertCompilerOptionsFromJson(opt,'/repo');
  const rejected=converted.errors.filter(d=>ts.flattenDiagnosticMessageText(d.messageText,' ').includes(key));
  const header={arm,option:Object.hasOwn(opt,key)?String(opt[key]):'unset',
     errors:converted.errors.map(d=>d.code).join('|'),rejected:rejected.map(d=>d.code).join('|')};
  if(rejected.length)return {header,rows:[]};
  const options={...converted.options,noEmit:true,skipLibCheck:true,types:[],typeRoots:[]};
  const host={
    getCurrentDirectory:()=>'/repo',getDefaultLibFileName:o=>'/lib/'+ts.getDefaultLibFileName(o),
    writeFile:()=>{throw Error('emit')},getDirectories:()=>[],
    fileExists:n=>contents.has(norm(n)),readFile:n=>contents.get(norm(n)),
    getSourceFile:(n,target)=>contents.has(norm(n))?ts.createSourceFile(n,contents.get(norm(n)),target,true):undefined,
    getCanonicalFileName:n=>n,useCaseSensitiveFileNames:()=>true,getNewLine:()=>'\n'
  };
  const prog=ts.createProgram(roots,options,host);
  const checker=prog.getTypeChecker();
  const rows=[];
  for(const src of prog.getSourceFiles()){
    if(!src.fileName.startsWith('/repo/')) continue;
    const file=src.fileName.slice(6);
    const stat={file,bare:0,any:0,unknown:0,other:0,noBinding:0,syntax:src.parseDiagnostics.length,
      unresolved:0,otherErrors:0,sites:[],explicit:[],binding:[]};
    const symbols=new Map();
    function collect(n){
      if(ts.isCatchClause(n)){
        const v=n.variableDeclaration;
        const category=!v?'noBinding':!ts.isIdentifier(v.name)?'other':!v.type?'bare':
          v.type.kind===ts.SyntaxKind.AnyKeyword?'any':
          v.type.kind===ts.SyntaxKind.UnknownKeyword?'unknown':'other';
        stat[category]++;
        if(category==='bare'||category==='unknown'||category==='any'){
          symbols.set(checker.getSymbolAtLocation(v.name),category);
          stat.binding.push(checker.typeToString(checker.getTypeAtLocation(v.name)));
        }
      }
      ts.forEachChild(n,collect);
    }
    collect(src);
    const diag=prog.getSemanticDiagnostics(src);
    stat.annotation1196=diag.filter(x=>x.code===1196).length;
    const target=new Set(diag.filter(x=>x.code===2571).map(x=>x.start));
    function locate(n){
      if(ts.isIdentifier(n)&&target.has(n.getStart(src))){
        const sym=checker.getSymbolAtLocation(n);
        if(sym&&symbols.has(sym)){
          const p=src.getLineAndCharacterOfPosition(n.getStart(src));
          stat[symbols.get(sym)==='bare'?'sites':'explicit'].push((p.line+1)+':'+(p.character+1));
        }
      }
      ts.forEachChild(n,locate);
    }
    if(target.size)locate(src);
    stat.unresolved=diag.filter(x=>x.code===2307||x.code===2792).length;
    stat.otherErrors=diag.length-stat.sites.length-stat.explicit.length;
    rows.push(stat);
  }
  if(rows.length!==roots.length)throw Error('virtual root count');
  return {header,rows};
}
process.stdout.write(JSON.stringify(arms.map(measure)));
