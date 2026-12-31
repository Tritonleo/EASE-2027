"""No workflow. Empty context only. Verify the getter always throws before the call."""
import sys
import json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import ARMS, V, SAFE, directory, rows, run_node, sha, write_csv


def observe(root):
    builds = {r['arm']:r for r in rows(root/'build.csv')}
    env = json.loads(run_node(root,['-e',"""console.log(JSON.stringify({node:process.version,
        permissions:Object.fromEntries(['net','fs.write','child','worker','addons','ffi']
        .map(k=>[k,process.permission.has(k)]))}))"""])[1])
    assert env['node']=='v26.13.1' and not any(env['permissions'].values())
    env.update(plan=sha((V/'p076-plan.md').read_bytes()),flags=SAFE,caller=sha((V/'caller.ts').read_bytes()))
    assert len({builds[x]['caller'] for x in ARMS})==1
    for arm in ARMS:
        cwd = directory(root,arm)
        info = builds[arm]
        assert info['exit']=='0' and info['diagnostics']=='[]'
        assert sha((cwd/'lib/environment.js').read_bytes())==info['target_js']
        assert sha((cwd/'caller.js').read_bytes())==info['caller']
        assert sha((cwd/'caller.ts').read_bytes())==env['caller']
        assert b'github.context.repo' in (cwd/'lib/environment.js').read_bytes()
        context = (cwd.parent/'node_modules/@actions/github/lib/context.js').read_text(encoding='utf8')
        assert 'throw new Error("context.repo requires a GITHUB_REPOSITORY' in context
    logs=[]
    pairs=[]
    for fixture in ['missing','empty']:
        seen={}
        for n,order in enumerate([ARMS,ARMS[::-1]],1):
            for idx,arm in enumerate(order,1):
                cwd=directory(root,arm)
                rc,out,err=run_node(cwd,['caller.js',fixture],cwd.parent/'node_modules')
                assert not rc and not err and 'ERR_ACCESS_DENIED' not in out
                # A bare stack frame can contain a JSON-escaped Windows path.
                for prefix in (json.dumps(str(cwd),ensure_ascii=False)[1:-1],str(cwd),cwd.as_posix()):
                    out = out.replace(prefix,'<run>')
                lines=out.splitlines()
                obs,=[json.loads(x[4:]) for x in lines if x.startswith('OBS ')]
                assert obs['fixture']==fixture and obs['branch'] in ('fulfilled','rejected')
                assert str(root) not in out and str(root) not in str(obs.get('message',''))
                assert all(str(root) not in frame and root.as_posix() not in frame for frame in obs['frames'])
                if n==2:
                    assert seen[arm]==(obs,lines)
                seen[arm]=(obs,lines)
                logs.append(dict(arm=arm,repeat=n,order=idx,**obs,stdout=lines,stderr=err))
                print(fixture,n,arm,obs['branch'],obs['kind'],obs['message'],flush=True)
        pairs.append(dict(fixture=fixture,**{x:seen[x][0]['branch'] for x in ARMS},
                          **{x+'_kind':seen[x][0]['kind'] for x in ARMS}))
    (root/'environment.json').write_bytes((json.dumps(env,indent=2)+'\n').encode())
    (root/'observations.jsonl').write_bytes(b''.join((json.dumps(l)+'\n').encode() for l in logs))
    write_csv(root/'pairs.csv',pairs)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use without -O')
    observe(Path(sys.argv[1]).resolve())
