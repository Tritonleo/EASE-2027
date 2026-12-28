"""Positive and negative controls for matched binding references, distinct from real inputs."""
from score8 import *

def controls(cache,v):
    path='src/old.ts'
    source='export {}; try {} catch (e) { e.message }'
    files={'tsconfig.json':'{"compilerOptions":{"strict":true},"include":["src/**/*"]}',
        'outside.ts':'try {} catch(z) { z.message }',path:source,
        'src/new.ts':'''
        export {};
        try {} catch (e) { e.message }
        try {} catch (e) {}
        try {} catch (e) { (e as Error).message }
        try {} catch (e) { if (e instanceof Error) e.message }
        try {} catch (e) { { const e:any = {}; e.message; } }
        '''}
    insertion={path:[source.index('e)')+1]}
    rows_out=[]
    for arm in ('G','L'):
        obs=node(cache,v,files,arm,insertion if arm=='L' else None)
        assert set(obs['files'])=={path,'src/new.ts'}
        prior=obs['files'][path]['items'][0]
        assert prior['type']=='any' and not prior['d2571']
        cases=['direct','ignored','assertion','guard','shadow']
        for name,x in zip(cases,obs['files']['src/new.ts']['items'],strict=True):
            assert x['type']==('any' if arm=='G' else 'unknown')
            assert len(x['d2571'])==int(arm=='L' and name=='direct')
            assert x['uses']=={'direct':1,'ignored':0,'assertion':1,'guard':2,'shadow':0}[name]
            assert x['casts']==int(name=='assertion')
            rows_out.append(dict(ts=v,arm=arm,example=name,old_type=prior['type'],new_type=x['type'],
                uses=x['uses'],casts=x['casts'],ts2571=len(x['d2571'])))
    return rows_out

def confirm(cache,out):
    versions={r['version'] for p in ('','extra-') for r in rows(HERE/(p+'results.csv'))}
    versions.update(r['ts'] for r in rows(HERE/'uses.csv'))
    jobs=[dict(id=v) for v in sorted(versions)]
    done=parallel(jobs,lambda r:controls(cache,r['id']),3)
    assert len(done)==len(jobs)
    write(out/'controls.csv',[x for a in done for x in a])

if __name__=='__main__':
    confirm(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
