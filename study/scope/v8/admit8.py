"""Establish eligible new uses before scoring diagnostics."""
from discover8 import *
from itertools import groupby

def programs(cache,r,ref,mode='boundary'):
    d=bare(cache,r['id'],'window')
    m=tree(d,ref)
    files,omitted=read_files(d,r,m)
    res=node(cache,r['new_ts'],files,mode=mode)
    assert res['status']=='ok'
    return files,omitted,res

def admit(cache,r,items):
    decisions=[]
    for sha,batch in groupby(items,key=lambda a:a['sha']):
        candidates=list(batch)
        if not any(a['reason'] in ('candidate','concurrent_loss') for a in candidates):continue
        files,omitted,res=programs(cache,r,sha)
        for a in candidates:
            if a['reason'] not in ('candidate','concurrent_loss'):continue
            n=a['path']
            if n in omitted:why='omitted'
            elif n not in res['files']:why='outside'
            elif res['files'][n]['syntax']:why='syntax'
            elif not res['strict']:why='strict_changed'
            elif res['configErrors']:why='config_errors'
            else:
                item=res['files'][n]['items'][int(a['order'])]
                assert item['signature']==a['signature'] and item['kind']=='bare'
                why='review' if a['losses']!='0' else 'include'
            decisions.append(dict(**a,compiled=len(res['files']),omitted=len(omitted),config_errors=res['configErrors'],
                 local=res['local'],status=why))
    return decisions

def admissions(cache,out,prefix=''):
    work=[r for r in rows(HERE/(prefix+'history.csv')) if r['status']=='ok']
    candidates=rows(HERE/(prefix+'candidates.csv'))
    result=parallel(work,lambda r:admit(cache,r,[x for x in candidates if x['id']==r['id']]),2)
    assert len(result)==len(work)
    table=[x for group in result for x in group]
    dump(out,prefix+'admit',table,['id','sha','path','order','status'])
    print(Counter(x['status'] for x in table))
if __name__=='__main__':
    admissions(Path(sys.argv[1]),HERE,sys.argv[2] if len(sys.argv)>2 else '')
