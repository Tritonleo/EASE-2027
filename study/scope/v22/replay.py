"""Offline build and replay. No external services, package installation or project scripts."""
import argparse
import base64
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path, PurePosixPath

V = Path(__file__).resolve().parent
P, D = V.parent/'v16', V.parent/'v20'
NODE = shutil.which('node')
SAFE = ['--permission', '--no-global-search-paths', '--unhandled-rejections=strict']
ENV = {k:v for k,v in os.environ.items() if k.upper() == 'SYSTEMROOT'}
HUB, FETCH = 'src/EzloHub.ts', 'src/utils/fetch.ts'
ENTRY = ['fetchJSON','fetchHTML','fetchPOST','fetchDELETE']
ORDER = ['A','S','T','H']


def sha(b):
    return hashlib.sha256(b).hexdigest()


def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def write_csv(path, data):
    with path.open('w', encoding='utf8',newline='') as f:
        wr = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator='\n')
        wr.writeheader()
        wr.writerows(data)


def put(p, b):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(b)


def run_node(cwd, args, modules=None, compiling=False, no_emit=False):
    cmd = [NODE,*SAFE,'--allow-fs-read='+str(cwd)]
    if modules:
        cmd.append('--allow-fs-read='+str(modules))
    if compiling:
        cmd.append('--allow-fs-write='+str(cwd))
    checking = compiling or no_emit
    if no_emit:
        assert not compiling and '--noEmit' in args
    p = subprocess.run(cmd + list(map(str,args)), cwd=cwd, env=ENV, stdin=subprocess.DEVNULL,
                       capture_output=True,timeout=120 if checking else 18)
    err = p.stderr.decode()
    if 'ERR_ACCESS_DENIED' in err or (not checking and p.returncode) or (checking and err):
        raise RuntimeError((cwd.name,p.returncode,err[:900]))
    return p.returncode, p.stdout.decode(), err


def p_cache(work, root):
    repo = work/'v10/window/P308.git'
    src = {k:{} for k in ['A','U','H']}
    sources = rows(P/'sources.csv')
    oids = [r['blob'] for r in sources]
    assert all(re.fullmatch('[0-9a-f]{40}',o) for o in oids)
    blobs = io.BytesIO(subprocess.check_output(['git','--no-lazy-fetch','-C',str(repo),'cat-file','--batch'],
                   input=('\n'.join(oids)+'\n').encode(),env=dict(os.environ,GIT_ALLOW_PROTOCOL='file'),timeout=30))
    for row in sources:
        oid, kind, size = blobs.readline().decode().split()
        assert oid == row['blob'] and kind == 'blob'
        b = blobs.read(int(size))
        assert blobs.read(1) == b'\n'
        assert sha(b) == row['sha256']
        src[row['snapshot']][row['path']] = b
    # Only cached tarballs, verified against the prior manifest. No npm hooks.
    for item in rows(P/'packages.csv'):
        b = (work/'v16/npm'/(sha(item['url'].encode())+'.tgz')).read_bytes()
        algo, val = item['integrity'].split('-',1)
        assert sha(b) == item['sha256'] and base64.b64encode(hashlib.new(algo,b).digest()).decode()==val
        dest = root/'node_modules'/item['path']
        assert dest.resolve().is_relative_to(root/'node_modules')
        with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz') as tar:
            for m in tar:
                if not m.isfile() or not m.name.endswith(('.js','.json','.d.ts','.cjs')):
                    continue
                parts = PurePosixPath(m.name).parts[1:]
                assert parts and all(re.fullmatch(r'[\w@.+-]+',x) and x!='..' for x in parts)
                path = dest.joinpath(*parts)
                assert not path.exists() and path.resolve().is_relative_to(dest)
                put(path,tar.extractfile(m).read())
    a, u = src['A'], src['U'][HUB]
    assert u.count(b'return err;') == 1 and u.replace(b'return err;',b'throw err;') == a[HUB]
    assert u.count(b'catch(err)') == 1
    variants = {'A':a[HUB], 'U':u, 'S':u.replace(b'catch(err)',b'catch(err: any)'),
                'T':u.replace(b'return err;',b'return err as EzloHub;'),
                'E':u.replace(b'return err;',b'return err as Error;')}
    return {k:{**a,HUB:b} for k,b in variants.items()} | {'H':src['H']}


def d_cache(work):
    src = {'A':{},'H':{}}
    for row in rows(D/'sources.csv'):
        ref, name = row['ref'], row['path']
        if name.startswith('dist/'):
            continue
        base = work/'v20/full'/ref
        b = ((base if name=='package-lock.json' else base/('compile-'+ref))/name).read_bytes()
        assert sha(b) == row['sha256'], name
        src[ref][name] = b
    a,h = src['A'][FETCH],src['H'][FETCH]
    assert a.isascii() and h.isascii()
    for n,pos in enumerate(rows(D/'positions.csv')[:4],1):
        assert pos['site']==ENTRY[n-1]
        i,j = int(pos['new_start']),int(pos['new_end'])
        old = h[int(pos['old_start']):int(pos['old_end'])]
        assert sha(a[i:j])==pos['new_text'] and sha(old)==pos['old_text']
        assert old.count(b'err.message')==old.count(b'catch(err)')==1
        variants = {'U':old,'S':old.replace(b'catch(err)',b'catch(err: any)'),
                    'T':old.replace(b'err.message',b'(err as Error).message')}
        for k,v in variants.items():
            src[k+str(n)] = {**src['A'], FETCH:a[:i]+v+a[j:]}
    return src


def build(job):
    project,arm,cwd,modules,files = job
    hub = project=='P308'
    version = '4.3.5' if arm=='H' else '4.4.2'
    compiler = modules/('historical/typescript' if hub and arm=='H' else 'typescript')
    assert json.loads((compiler/'package.json').read_bytes())['version']==version
    for path,b in files.items():
        if path!='package-lock.json':
            assert (cwd/path).resolve().is_relative_to(cwd)
            put(cwd/path,b)
    flags = ['--newLine','lf'] if hub else []
    status, out, _ = run_node(cwd,[compiler/'lib/tsc.js','-p','.','--pretty','false',*flags],modules,True)
    msgs = out.strip().splitlines()
    folder = cwd/('lib/cjs' if hub else 'dist')
    def digest(ext):
        pairs = sorted((p.relative_to(folder if hub else cwd).as_posix(),sha(p.read_bytes()))
                       for p in folder.rglob('*'+ext))
        assert len(pairs)==(5 if hub else 53)
        return sha(json.dumps(pairs,separators=(',',':') if hub else None).encode())
    js, dts = digest('.js'), digest('.d.ts')
    target = HUB if hub else FETCH
    src = sha(files[target])
    if arm[0] not in ('T','E'):
        old, = [r for r in rows((P if hub else D)/'build.csv') if r['arm']==arm]
        assert (src,js,dts)==(old.get('source_sha256',old.get('source')),old['js'],old['declarations']),arm
        assert msgs==json.loads(old['diagnostics'])
    caller = ''
    if hub and not msgs and status==0 and arm in ORDER:
        put(cwd/'caller.ts',(P/'caller.ts').read_bytes())
        code, text, _ = run_node(cwd,[modules/'typescript/lib/tsc.js','--strict','--target','es2019',
            '--module','commonjs','--esModuleInterop','--newLine','lf','--pretty','false','caller.ts'],modules,True)
        assert not code and not text
        caller = sha((cwd/'caller.js').read_bytes())
        assert caller==rows(P/'build.csv')[0]['caller_js']
    elif not hub:
        put(folder/'package.json',b'{"type":"module"}\n')
        put(cwd/'invoke20.mjs',(D/'invoke20.mjs').read_bytes())
    print(project,arm,version,status,msgs[:1],flush=True)
    return dict(project=project,arm=arm,ts=version,exit=status,diagnostics=json.dumps(msgs),
                source=src,js=js,declarations=dts,caller_js=caller)


def observe(job,spec):
    project, arm, cwd, modules, _ = job
    if project=='P308':
        path = cwd/'fixture.json'
        if spec['fixture'] is None:
            path.unlink(missing_ok=True)
        else:
            put(path,spec['fixture'].encode())
        assert (spec['call']=='resolver')==('demo-hub' in (spec['fixture'] or ''))
        _,out,err = run_node(cwd,['caller.js',spec['call']],modules)
        for val in (json.dumps(str(cwd),ensure_ascii=False)[1:-1],str(cwd),cwd.as_posix()):
            out=out.replace(val,'<run>')
        assert not err and str(cwd.parent.name) not in out and 'ERR_ACCESS_DENIED' not in out
        rec, = [json.loads(x[7:]) for x in out.splitlines() if x.startswith('RESULT ')]
        return dict(callback=rec['branch'],out={k:rec[k] for k in ('message','payload')},stdout=out,stderr=err)
    _,out,err = run_node(cwd,['invoke20.mjs',spec['call'],spec['case'],cwd/'dist/utils/fetch.js'],modules)
    lines = out.splitlines()
    r = json.loads(lines[-1].removeprefix('V20 '))
    assert (r['entry'],r['input'])==(spec['call'],spec['case'])
    assert 'ERR_ACCESS_DENIED' not in err+out
    return dict(callback=r['callback'],out=r['out'],stdout=lines[:-1],stderr=err.splitlines())


def series(jobs,builds,project,n,spec):
    def key(arm):
        return (project,arm+(str(n) if n and arm in ['S','T','U'] else ''))
    active = [k for k in ORDER if not builds[key(k)]['exit'] and builds[key(k)]['diagnostics']=='[]']
    label = dict(project=project,entry=spec['call'],case=spec['case'])
    logs,seen = [],{}
    for r,order in enumerate((active,active[::-1]),1):
        for seq,arm in enumerate(order,1):
            obs = observe(jobs[key(arm)],spec)
            if r==2:
                assert obs==seen[arm],(label,arm)
            seen[arm]=obs
            logs.append(dict(**label,arm=key(arm)[1],repeat=r,order=seq,**obs))
    def outcome(k):
        return (seen[k]['callback'],seen[k]['out'])
    def compare(field,k):
        return int(builds[key('T')][field]==builds[key(k)][field])
    states = {k:seen[k]['callback'] if k in seen else 'not_run' for k in ORDER}
    result = dict(**label,T_arm=key('T')[1],**states,decl_AT=compare('declarations','A'),
                  js_TS=compare('js','S'),js_TU=compare('js','U'),js_AT=compare('js','A'))
    if 'T' in active:
        result.update(diff_AT=int(states['A']!=states['T']),match_TS=int(outcome('T')==outcome('S')),
                      match_TH=int(outcome('T')==outcome('H')))
    else:
        result.update(diff_AT='',match_TS='',match_TH='')
    print(project,spec['call'],spec['case'],*states.values(),flush=True)
    return result,logs


def main(work,out):
    if not __debug__:
        raise RuntimeError('Run without -O')
    out.mkdir(exist_ok=True,parents=True)
    with ExitStack() as stack:
        def tmp(folder):
            return Path(stack.enter_context(tempfile.TemporaryDirectory(dir=folder,prefix='v22_')))
        root = tmp(out)
        check = """const permissions=Object.fromEntries(['net','fs.write','child','worker','addons','ffi']
                   .map(x=>[x,process.permission.has(x)]));
                   console.log(JSON.stringify({node:process.version,platform:process.platform,permissions}));"""
        meta = json.loads(run_node(root,['-e',check])[1])
        assert meta['node']=='v26.13.1' and not any(meta['permissions'].values())
        meta.update(protocol=sha((V/'protocol.md').read_bytes()),flags=SAFE,
                    caller=sha((P/'caller.ts').read_bytes()),invoke=sha((D/'invoke20.mjs').read_bytes()))
        (out/'environment.json').write_bytes((json.dumps(meta,indent=2)+'\n').encode())
        jobs = {}
        for arm,files in p_cache(work,root).items():
            jobs['P308',arm] = ('P308',arm,root/arm,root/'node_modules',files)
        for arm,files in d_cache(work).items():
            base=work/'v20/full'/('H' if arm=='H' else 'A')
            jobs['D015',arm] = ('D015',arm,tmp(base),base/'node_modules',files)
        with ThreadPoolExecutor(2) as pool:
            builds = dict(zip(jobs,pool.map(build,jobs.values())))
        write_csv(out/'build.csv',list(builds.values()))
        pairs,logs = [],[]
        cases = [('P308',0,json.loads(x)) for x in (P/'inputs.jsonl').read_bytes().splitlines()]
        for args in cases:
            pair,records=series(jobs,builds,*args)
            pairs.append(pair)
            logs.extend(records)
        # D015 inputs are memory-only. Preserve the order within each pair.
        dcases = [('D015',n,dict(call=entry,case=x)) for n,entry in enumerate(ENTRY,1)
                  for x in ('string','object','ok','default','broken')]
        with ThreadPoolExecutor(3) as pool:
            for pair, records in pool.map(lambda a:series(jobs,builds,*a),dcases):
                pairs.append(pair)
                logs.extend(records)
        write_csv(out/'pairs.csv',pairs)
        (out/'observations.jsonl').write_bytes(b''.join((json.dumps(r,ensure_ascii=False)+'\n').encode() for r in logs))
        print(len(pairs),len(logs),'recorded')


if __name__=='__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('work',type=Path)
    ap.add_argument('out',type=Path)
    args=ap.parse_args()
    main(args.work.resolve(),args.out.resolve())
