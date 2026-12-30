const fs=require('node:fs');
const ts=require(process.cwd()+'/node_modules/typescript');
const opts=ts.convertCompilerOptionsFromJson(JSON.parse(fs.readFileSync('tsconfig.json','utf8')).compilerOptions,process.cwd());
if(ts.version!=='4.7.3'||opts.errors.length) throw Error('config');
for(const fileName of process.argv.slice(2)){
  const r=ts.transpileModule(fs.readFileSync(fileName,'utf8'),{fileName,compilerOptions:opts.options,reportDiagnostics:true});
  if(r.diagnostics.length) throw Error('transpile');
  fs.writeFileSync(fileName.slice(0,-3)+'.js',r.outputText);
}
