// Compiler and standard library are pinned. Every client file lives in a read-only virtual map.
const fs=require('fs'),path=require('path'),crypto=require('crypto');
const root=process.argv[2], req=JSON.parse(fs.readFileSync(0,'utf8'));
const version=req.version;
if(!/^4\.[3-9]\.\d+$/.test(version)&&
   !(req.mode==='paired13'&&['5.0.2','5.1.3','5.1.6'].includes(version)))throw Error('version range');
const alias=version==='4.3.5'?'old-ts':version==='4.4.4'?'next-ts':'ts'+version.replaceAll('.','');
const ts=require(path.join(root,'node_modules',alias));
if(ts.version!==version)throw Error('wrong version');
const key='useUnknownInCatchVariables';
const printer=ts.createPrinter({removeComments:true,newLine:ts.NewLineKind.LineFeed});
const hash=v=>crypto.createHash('sha256').update(v).digest('hex');
const norm=n=>path.posix.resolve('/repo',n);
function contextOf(n,src){
  const start=n.parent.tryBlock;
  const owners=[];
  for(let p=n.parent;p;p=p.parent){
    if(p.name&&(ts.isFunctionLike(p)||ts.isVariableDeclaration(p)||ts.isClassDeclaration(p)
      ||ts.isPropertyDeclaration(p)||ts.isPropertyAssignment(p))) owners.push(p.name.getText(src));
  }
  return {scope:owners.length?hash(owners.join('/')):'',tryHash:hash(printer.printNode(ts.EmitHint.Unspecified,start,src))};
}
function readKind(n){
  const p=n.parent;
  if(ts.isBinaryExpression(p)&&p.left===n&&p.operatorToken.kind===ts.SyntaxKind.EqualsToken)return 'write';
  if(ts.isAsExpression(p)||ts.isTypeAssertionExpression(p))return 'cast';
  if(ts.isTypeOfExpression(p)||(ts.isBinaryExpression(p)&&p.operatorToken.kind===ts.SyntaxKind.InstanceOfKeyword))return 'guard';
  if((ts.isPropertyAccessExpression(p)||ts.isElementAccessExpression(p))&&p.expression===n)return 'property';
  if(ts.isVariableDeclaration(p)&&p.initializer===n)return 'alias';
  if(ts.isCallExpression(p)||ts.isNewExpression(p))return 'call';
  return 'other';
}
function clauses(src){
  const result=[];
  function visit(n){
    if(ts.isCatchClause(n)){
      const v=n.variableDeclaration;
      const kind=!v?'none':!ts.isIdentifier(v.name)?'other':!v.type?'bare':
        v.type.kind===ts.SyntaxKind.AnyKeyword?'any':v.type.kind===ts.SyntaxKind.UnknownKeyword?'unknown':'other';
      const block=printer.printNode(ts.EmitHint.Unspecified,n.block,src);
      result.push({order:result.length,line:1+src.getLineAndCharacterOfPosition(n.getStart(src)).line,
        kind,signature:hash((v?.name.getText(src)||'')+'\n'+block),body:hash(block),
        ...contextOf(n,src),...(req.mode==='references'?{rawSig:hash(n.getText(src))}:{}),
        ...(req.mode==='ranges12'?{start:n.getStart(src),stop:n.end}:{}),
        end:v?.name.end || 0,node:v});
    }
    ts.forEachChild(n,visit);
  }
  visit(src);
  return result;
}
const clean=({node,...rest})=>rest;
function scan(files){
  const result={};
  for(const [name,text] of Object.entries(files)){
    const src=ts.createSourceFile(name,text,ts.ScriptTarget.Latest,true);
    result[name]={syntax:src.parseDiagnostics.length,items:clauses(src).map(clean)};
  }
  return result;
}
function analyze(){
  const contents=new Map();
  for(const [n,raw] of Object.entries(req.files)){
    if(norm(n)!=='/repo/'+n)throw Error('bad path');
    let text=raw;
    for(const pos of [...(req.insert?.[n]||[])].sort((a,b)=>b-a)){
      if(pos<=0||pos>text.length)throw Error('invalid insertion');
      text=text.slice(0,pos)+': any'+text.slice(pos);
    }
    contents.set(norm(n),text);
  }
  const names=[...contents.keys()];
  const libdir=path.dirname(ts.getDefaultLibFilePath({}));
  for(const n of fs.readdirSync(libdir).filter(x=>/^lib(\.[\w.]+)?\.d\.ts$/.test(x)))
    contents.set('/lib/'+n,fs.readFileSync(path.join(libdir,n),'utf8'));
  const entries=dir=>{
    const prefix=norm(dir)+'/';
    const files=[],directories=new Set();
    for(const name of names)if(name.startsWith(prefix)){
      const rest=name.slice(prefix.length);
      if(rest.includes('/'))directories.add(rest.split('/')[0]);else files.push(rest);
    }
    return {files,directories:[...directories]};
  };
  const host={
    useCaseSensitiveFileNames:true,getCurrentDirectory:()=>'/repo',
    fileExists:n=>contents.has(norm(n)),readFile:n=>contents.get(norm(n)),
    readDirectory:(p,e,x,i,d)=>ts.matchFiles(p,e,x,i,true,'/repo',d,entries,n=>n,
       dir=>names.some(n=>n.startsWith(norm(dir)+'/'))),
    onUnRecoverableConfigFileDiagnostic:()=>{}
  };
  const project=req.project??'tsconfig.json';
  if(norm(project)!=='/repo/'+project)throw Error('bad project');
  const conf=ts.getParsedCommandLineOfConfigFile(norm(project),{},host);
  if(!conf)return {status:'bad_config'};
  const options={...conf.options,noEmit:true,skipLibCheck:true,types:[],typeRoots:[]};
  if(req.ambient?.length){
    if(!req.ambient.every(n=>['node','jest','jasmine','vscode'].includes(n)))throw Error('ambient package');
    options.types=req.ambient;
    options.typeRoots=['/repo/node_modules/@types'];
  }
  const errors=conf.errors.map(x=>x.code);
  const meta={strict:options.strict===true,local:options[key]===undefined?'unset':String(options[key]),
     configErrors:errors.join('|'),status:'ok'};
  if(req.mode==='context12'||req.mode==='build12'){
    meta.types=conf.options.types??null;
    meta.typeRoots=conf.options.typeRoots??null;
    meta.references=conf.projectReferences?.length||0;
  }
  if(req.arm==='G')options[key]=false;
  if(req.arm==='D'||req.arm==='L')delete options[key];
  const standard=req.mode==='standardEmit';
  const focusedEmit=req.mode==='paired13'&&req.emitFocus===true;
  const audit=req.mode==='emitHashes'||standard;
  if(audit||focusedEmit)Object.assign(options,{noEmit:false,noEmitOnError:false});
  if(standard||focusedEmit)Object.assign(options,{outDir:'/repo/dist',sourceMap:false,inlineSourceMap:false,
    inlineSources:false,incremental:false,composite:false,emitDeclarationOnly:false,declarationMap:false,declaration:false});
  if(focusedEmit&&req.declaration14)options.declaration=true;
  const program=ts.createProgram(conf.fileNames,options,{
    ...host,getDefaultLibFileName:o=>'/lib/'+ts.getDefaultLibFileName(o),getDirectories:n=>entries(n).directories,
    writeFile:()=>{throw Error('emit')},getCanonicalFileName:n=>n,useCaseSensitiveFileNames:()=>true,getNewLine:()=>'\n',
    getSourceFile:(n,target)=>contents.has(norm(n))?ts.createSourceFile(n,contents.get(norm(n)),target,true):undefined
  });
  const checker=req.mode==='boundary'||req.mode==='build12'?null:program.getTypeChecker();
  if(req.mode==='paired13')meta.programSyntax=program.getSyntacticDiagnostics().length;
  const results={};
  for(const src of program.getSourceFiles()){
    const n=src.fileName;
    if(!n.startsWith('/repo/')||src.isDeclarationFile||!/\.(ts|tsx)$/.test(n))continue;
    if(req.focus&&!req.focus.includes(n.slice(6)))continue;
    if(!checker){
      results[n.slice(6)]={syntax:src.parseDiagnostics.length,items:clauses(src).map(clean)};
      continue;
    }
    const diag=['references','context12','assert14'].includes(req.mode)?[]:program.getSemanticDiagnostics(src);
    const symbols=new Map(), positions=new Map();
    const items=clauses(src);
    if(req.mode==='paired13'){
      // The printer can render a bound tree differently from a fresh syntax-only tree.
      // Validate both against the very same span before attaching the historical scan key.
      const parsed=ts.createSourceFile(n,src.text,ts.ScriptTarget.Latest,true);
      const raw=clauses(parsed);
      if(raw.length!==items.length)throw Error('different catch count');
      for(const item of items){
        if(!item.node)continue;
        const scan=raw[item.order], clause=item.node.parent, match=scan.node?.parent;
        if(!match||item.kind!==scan.kind||clause.getStart(src)!==match.getStart(parsed)
           ||clause.end!==match.end||clause.getText(src)!==match.getText(parsed))throw Error('different clause');
        item.scanSig=scan.signature;
        item.rawBlock=hash(clause.block.getText(src));
      }
    }
    for(const a of items){
      a.type='';a.d2571=[];a.d18046=[];a.uses=0;a.casts=0;a.codes=[];
      a.usage=[];
      if(req.mode==='assert14'||req.assert14){
        a.assertions=[];a.refs=[];
        if(a.node){
          a.name=a.node.name.getText(src);
          a.start=a.node.parent.getStart(src);a.stop=a.node.parent.end;
          a.rawBlock=hash(a.node.parent.block.getText(src));
        }
      }
      if(req.mode==='context12')a.returns=[];
      if(req.mode==='calls'||req.mode==='parameters')a.calls=[];
      if(!a.node||a.kind==='other')continue;
      const clause=a.node.parent;
      if(req.flow14&&a.order===req.ordinal){
        const typeAt=expr=>checker.typeToString(checker.getTypeAtLocation(expr));
        const assigns=[],returns=[];
        for(const st of clause.block.statements){
          if(ts.isExpressionStatement(st)&&ts.isBinaryExpression(st.expression)&&
             st.expression.operatorToken.kind===ts.SyntaxKind.EqualsToken)
            assigns.push(typeAt(st.expression.right));
          if(ts.isReturnStatement(st)&&st.expression&&ts.isArrayLiteralExpression(st.expression))
            returns.push(typeAt(st.expression.elements[0]));
        }
        a.flow={assigns,returns};
        a.flowMessages=diag.filter(x=>x.start>=clause.getStart(src)&&x.start<clause.end)
          .map(x=>ts.flattenDiagnosticMessageText(x.messageText,' '));
      }
      if(req.mode==='paired13'){
        if(a.node.type){
          a.typeStart=a.node.type.getStart(src);
          a.typeStop=a.node.type.end;
        }
        a.reports=diag.filter(x=>x.start>=clause.getStart(src)&&x.start<clause.end)
          .map(x=>[x.code,1+src.getLineAndCharacterOfPosition(x.start).line]);
      }
      a.codes=diag.filter(x=>x.start>=clause.getStart(src)&&x.start<clause.end).map(x=>x.code).sort((a,b)=>a-b);
      if(req.mode==='forecast'||req.mode==='parameters'||req.assert14){
        const imported=new Set();
        function findImport(node){
          if(ts.isIdentifier(node)){
            const s=ts.isShorthandPropertyAssignment(node.parent)&&node.parent.name===node
              ?checker.getShorthandAssignmentValueSymbol(node.parent):checker.getSymbolAtLocation(node);
            for(let decl of s?.declarations||[]){
              if(!ts.isImportSpecifier(decl)&&!ts.isNamespaceImport(decl)&&!ts.isImportClause(decl))continue;
              while(decl&&!ts.isImportDeclaration(decl))decl=decl.parent;
              if(decl?.moduleSpecifier?.text)imported.add(decl.moduleSpecifier.text);
            }
          }
          ts.forEachChild(node,findImport);
        }
        findImport(clause.block);
        a.imports=[...imported].sort();
      }
      if(req.mode!=='references')a.type=checker.typeToString(checker.getTypeAtLocation(a.node.name));
      const sym=checker.getSymbolAtLocation(a.node.name);
      if(sym)symbols.set(sym,a);
    }
    for(const d of diag)if(d.code===2571||d.code===18046)positions.set(d.start,d.code);
    function visit(n){
      if(ts.isIdentifier(n)){
        const sym=ts.isShorthandPropertyAssignment(n.parent)&&n.parent.name===n
           ?checker.getShorthandAssignmentValueSymbol(n.parent):checker.getSymbolAtLocation(n);
        const row=symbols.get(sym);
        if(row && n!==row.node.name && (req.mode!=='references'||readKind(n)!=='write')){
          row.uses++;
          row.usage.push(readKind(n));
          if(row.assertions){
            let expr=n;
            while(ts.isParenthesizedExpression(expr.parent))expr=expr.parent;
            const p=expr.parent;
            const at=1+src.getLineAndCharacterOfPosition(n.getStart(src)).line;
            const cast=(ts.isAsExpression(p)||ts.isTypeAssertionExpression(p))&&p.expression===expr;
            row.refs.push({start:n.getStart(src),end:n.end,at,cast,kind:readKind(n)});
            if(cast){
              let ann=p.type;
              while(ts.isParenthesizedTypeNode(ann))ann=ann.type;
              const category=ann.kind===ts.SyntaxKind.AnyKeyword?'any':
                ann.kind===ts.SyntaxKind.UnknownKeyword?'unknown':'specific';
              const wrapper=ts.isParenthesizedExpression(p.parent)&&
                !/\/\*|\/\//.test(p.parent.getText(src))?p.parent:p;
              row.assertions.push({start:wrapper.getStart(src),end:wrapper.end,
                innerStart:p.getStart(src),innerEnd:p.end,at,category,
                syntax:ts.isAsExpression(p)?'as':'angle',type:p.type.getText(src),operand:expr.getText(src),
                padLeft:/[\w$]/.test(src.text[wrapper.getStart(src)-1]||''),
                padRight:/[\w$]/.test(src.text[wrapper.end]||'')});
            }
          }
          if(req.mode==='context12'){
            let expr=n;
            while(ts.isParenthesizedExpression(expr.parent))expr=expr.parent;
            if(ts.isReturnStatement(expr.parent)&&expr.parent.expression===expr){
              let owner=expr.parent.parent;
              while(owner&&!ts.isFunctionLike(owner))owner=owner.parent;
              const ann=owner?.type;
              function bufferType(node){
                return (ts.isTypeReferenceNode(node)&&ts.isIdentifier(node.typeName)&&node.typeName.text==='Buffer')
                  ||ts.forEachChild(node,bufferType);
              }
              const lineOf=t=>1+src.getLineAndCharacterOfPosition(t.getStart(src)).line;
              row.returns.push({at:lineOf(n),owner:owner?lineOf(owner):'',
                annotation:ann?printer.printNode(ts.EmitHint.Unspecified,ann,src).replace(/\s+/g,' '):'',
                buffer:!!(ann&&bufferType(ann))});
            }
          }
          if((req.mode==='calls'||req.mode==='parameters')&&ts.isCallExpression(n.parent)){
            const call=n.parent, j=call.arguments.indexOf(n);
            if(j>=0){
              const sig=checker.getResolvedSignature(call);
              const param=sig?.parameters[j];
              const decl=param?.valueDeclaration||param?.declarations?.[0];
              const type=param&&checker.getTypeOfSymbolAtLocation(param,n);
              const file=decl?.getSourceFile()?.fileName;
              const typeKind=!type?'unresolved':type.flags & ts.TypeFlags.Unknown?'unknown':
                type.flags & ts.TypeFlags.Any?'any':type.flags & ts.TypeFlags.TypeParameter?'generic':'specific';
              const extra={};
              if(req.mode==='parameters'){
                const imported=new Set();
                const local=file?.startsWith('/repo/')&&!file.includes('/node_modules/');
                function walkType(t){
                  if(ts.isIdentifier(t)){
                    for(let link of checker.getSymbolAtLocation(t)?.declarations||[]){
                      if(!ts.isImportSpecifier(link)&&!ts.isNamespaceImport(link)&&!ts.isImportClause(link))continue;
                      while(link&&!ts.isImportDeclaration(link))link=link.parent;
                      if(link?.moduleSpecifier?.text)imported.add(link.moduleSpecifier.text);
                    }
                  }
                  if(ts.isImportTypeNode(t)&&ts.isLiteralTypeNode(t.argument)&&ts.isStringLiteral(t.argument.literal))
                    imported.add(t.argument.literal.text);
                  ts.forEachChild(t,walkType);
                }
                if(local&&decl.type)walkType(decl.type);
                extra.imports=[...imported].sort();
                extra.local=!!local;
                extra.callLine=src.getLineAndCharacterOfPosition(n.getStart(src)).line+1;
              }
              row.calls.push({index:j,kind:typeKind,declared:decl?.type?.getText()?.trim()==='any'?'any':
                decl?.type?.getText()?.trim()==='unknown'?'unknown':decl?.type?'other':'inferred',
                file:file?.startsWith('/repo/')?file.slice(6):file?'library':'',
                line:decl?decl.getSourceFile().getLineAndCharacterOfPosition(decl.getStart()).line+1:'',...extra});
            }
          }
          if(ts.isAsExpression(n.parent)||ts.isTypeAssertionExpression(n.parent))row.casts++;
        }
        if(row && positions.has(n.getStart(src))){
          const p=src.getLineAndCharacterOfPosition(n.getStart(src));
          row['d'+positions.get(n.getStart(src))].push((p.line+1)+':'+(p.character+1));
        }
      }
      ts.forEachChild(n,visit);
    }
    if(symbols.size)visit(src);
    results[n.slice(6)]={syntax:src.parseDiagnostics.length,unresolved:diag.filter(x=>[2307,2792,7016].includes(x.code)).length,
      all:diag.length,items:items.map(clean)};
    if(focusedEmit){
      const clause=items[req.ordinal].node.parent;
      const rest=diag.filter(x=>!(x.start>=clause.getStart(src)&&x.start<clause.end))
        .map(x=>x.code+'|'+ts.flattenDiagnosticMessageText(x.messageText,'\n')).sort();
      const js=[],decl=[];
      const report=program.emit(src,(name,text,bom)=>{
        if(/\.jsx?$/.test(name))js.push(hash((bom?'\uFEFF':'')+text));
        if(/\.d\.ts$/.test(name))decl.push(hash((bom?'\uFEFF':'')+text));
      });
      if(report.emitSkipped||report.diagnostics.length||js.length!==1)throw Error('focus emit incomplete');
      if(req.declaration14){
        if(decl.length!==1)throw Error('declaration emit incomplete');
        results[n.slice(6)].declaration=decl[0];
      }
      Object.assign(results[n.slice(6)],{js:js[0],outside:rest.length,otherHash:hash(JSON.stringify(rest))});
    }
    if(audit)results[n.slice(6)].messages=diag.map(d=>[d.code,hash(ts.flattenDiagnosticMessageText(d.messageText,'\n'))]);
    if(req.mode==='forecast'||req.mode==='parameters'||req.assert14){
      results[n.slice(6)].missing=diag.filter(d=>[2307,2792,7016].includes(d.code))
        .map(d=>src.text.slice(d.start,d.start+d.length).replace(/^['"]|['"]$/g,'')).sort();
    }
  }
  if(audit){
    const outputs=Object.create(null);
    const emission=program.emit(undefined,(name,text,bom)=>{
      const key=path.posix.relative('/repo',norm(name));
      if(standard&&key.endsWith('.json'))return;
      if(!key.startsWith('dist/')||!(/\.jsx?$/).test(key)||key in outputs)throw Error('unexpected JS output');
      outputs[key]=hash((bom?'\uFEFF':'')+text);
    });
    if(emission.emitSkipped||emission.diagnostics.length||!Object.keys(outputs).length)throw Error('incomplete emit');
    meta.outputs=outputs;
  }
  return {...meta,files:results};
}
process.stdout.write(JSON.stringify(req.mode==='scan'||req.mode==='ranges12'?scan(req.files):analyze()));
