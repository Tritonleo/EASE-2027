"""Confirm compilation boundaries and uses without reading diagnostic outputs."""
from events9 import *

def key(x):return x['id'],int(x['step']),x['path'],int(x['order'])

def vet(cache,r,events):
    groups=defaultdict(list)
    for a in events:groups[int(a['step'])].append(a)
    results=[]
    if not events:return results
    for i,d,h,m,changes in project(cache,r):
        if i not in groups:continue
        files,omitted=read_files(d,r,m)
        program=node(cache,r['new_ts'],files,mode='references')
        assert program['status']=='ok'
        for x in groups[i]:
            assert h==x['sha']
            path=x['path']
            if path not in program['files']:state='outside'
            elif program['files'][path]['syntax']:state='syntax'
            elif not program['strict']:state='strict_changed'
            elif program['configErrors']:state='config_errors'
            else:
                a=program['files'][path]['items'][int(x['order'])]
                # The TS printer can change with JSX/target options. Compare source bytes here.
                assert a['rawSig']==x['raw'] and a['kind']=='bare' and a['line']==int(x['line']),key(x)
                if int(x['uses'])!=a['uses']:state='symbol_conflict'
                elif x['risk']=='clear':state='include'
                else:state='review'
            results.append(dict(**x,compiled=len(program['files']),omitted=len(omitted),
                config_errors=program['configErrors'],local=program['local'],status=state))
        print(r['id'],i,len(results),flush=True)
    return results

def check_positions(cache,out,prefix=''):
    work=tracks(prefix)
    raw=rows(ROOT/(prefix+'events.csv'))
    data=parallel(work,lambda r:vet(cache,r,[x for x in raw if x['id']==r['id']]),2)
    assert len(data)==len(work)
    table=[x for y in data for x in y]
    assert len(table)==len(raw)
    dump(out,prefix+'admission',table,['id','step','status'])
    print(Counter(x['status'] for x in table))

if __name__=='__main__':
    check_positions(Path(sys.argv[1]),ROOT,sys.argv[2] if len(sys.argv)>2 else '')
