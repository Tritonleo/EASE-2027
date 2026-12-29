"""Handwritten isolation check using tsc itself, no repository sources or compiler.cjs."""
from pathlib import Path
import csv,hashlib,json,re,subprocess,sys,tempfile
V14=Path(__file__).resolve().parent
VERSIONS={'ts442':'4.4.2','ts463':'4.6.3','ts516':'5.1.6'}
TEMPLATE="""export async function pair<T>(work: Promise<T>): Promise<[null, T] | [Error, null]> {
    let problem: Error | void;
    try {
        return [null, await work];
    } catch (caught%s) {
        problem = %s;
        return [%s, null];
    }
}
"""
CASES={'A':('','caught as Error','problem'),
       'B':(': any','caught as Error','problem'),
       'C':(': any','caught','problem'),
       'D':('','caught','problem'),
       'E':(': any','caught','problem as Error')}

def cli14(cache,out):
    rows=[]
    for alias,version in VERSIONS.items():
        install=(cache/'node_modules'/alias).resolve()
        assert json.loads((install/'package.json').read_text(encoding='utf8'))['version']==version
        with tempfile.TemporaryDirectory(dir=cache) as td:
            root=Path(td)
            for arm,parts in CASES.items():
                (root/(arm+'.ts')).write_text(TEMPLATE%parts,encoding='utf8',newline='\n')
            opts=dict(target='es2019',module='commonjs',strict=True,types=[],declaration=True,
                      noEmitOnError=False,newLine='lf',skipLibCheck=True)
            (root/'tsconfig.json').write_text(json.dumps(dict(compilerOptions=opts)),encoding='utf8')
            cmd=['node',str(install/'bin/tsc'),'--pretty','false','--project','tsconfig.json']
            p=subprocess.run(cmd,cwd=root,capture_output=True,timeout=100)
            errors=p.stdout.decode('utf8').splitlines()
            assert p.returncode==2 and not p.stderr,(p.returncode,p.stderr)
            events={k:[] for k in CASES}
            for line in errors:
                if line.startswith(' '):continue
                m=re.match(r'^([ABCDE])\.ts\((\d+),\d+\): error TS(\d+):',line)
                assert m,line
                events[m[1]].append(m[3]+'@'+m[2])
            def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
            for arm in CASES:
                rows.append(dict(ts=version,arm=arm,at='|'.join(events[arm]),js=sha(root/(arm+'.js')),
                                 declaration=sha(root/(arm+'.d.ts'))))
    with (out/'cli.csv').open('w',encoding='utf8',newline='') as f:
        writer=csv.DictWriter(f,list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

if __name__=='__main__':cli14(Path(sys.argv[1]),V14)
