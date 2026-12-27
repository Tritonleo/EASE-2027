"""X1F. Fill all gaps between X1 endpoints, using exactly the X1 workflow and inputs."""
import json
from pathlib import Path
import sys
import re
from importlib import metadata
from packaging.requirements import Requirement
from expand import run
from assets import HERE,rows,write_csv,read,digest,unpack,releases
from xresults import event,read_pair,verify,checksum
from audit import merge,combine

def catalog(cache):
    index=cache/'yamllint-index.json'
    if not index.exists(): index.write_bytes(read('https://pypi.org/pypi/yamllint/json'))
    coarse={r['version']:r for r in releases() if r['project']=='yamllint'}
    all_steps=[]
    for v,files in json.loads(index.read_bytes())['releases'].items():
        if not re.fullmatch(r'\d+\.\d+\.\d+',v) or not (1,32,0)<=tuple(map(int,v.split('.')))<=(1,38,0):
            continue
        keep=[f for f in files if not f['yanked']]
        if not keep: continue
        wh,=[f for f in keep if f['filename'].endswith('py3-none-any.whl')]
        r=dict(project='yamllint',version=v,checkpoint=coarse[v]['checkpoint'] if v in coarse else v,
             group='window' if v in coarse else 'extra',uploaded=min(f['upload_time_iso_8601'] for f in keep),
             wheel=wh['filename'],wheel_sha256=wh['digests']['sha256'],url=wh['url'])
        assert r['wheel']==f'yamllint-{v}-py3-none-any.whl' and r['url'].startswith('https://files.pythonhosted.org/')
        if v in coarse: assert r['wheel_sha256']==coarse[v]['wheel_sha256']
        all_steps.append(r)
    return sorted(all_steps,key=lambda r:r['uploaded'])

def prepare(cache,out):
    records=catalog(cache)
    if (HERE/'x1/fine-releases.csv').exists():
        fixed=rows(HERE/'x1/fine-releases.csv')
        assert [(r['version'],r['wheel_sha256']) for r in fixed]==[(r['version'],r['wheel_sha256']) for r in records]
    for r in records:
        path=cache/r['wheel']
        if not path.exists():
            data=read(r['url'])
            assert digest(data)==r['wheel_sha256']
            path.write_bytes(data)
        site=unpack(cache,r)
        dist,=metadata.distributions(path=[str(site)])
        assert dist.version==r['version']
        for raw in dist.requires or []:
            req=Requirement(raw)
            if req.marker and not req.marker.evaluate(): continue
            assert metadata.version(req.name) in req.specifier
        comments=(site/'yamllint/rules/comments.py').read_bytes()
        r['comments_sha256']=digest(comments)
        r['message_with_expected']=int(b'too few spaces before comment: expected' in comments)
    write_csv(out/'fine-releases.csv',records)
    return [r for r in records if r['group']=='extra']

def analyze(cache,out):
    details,summary,observations=[],[],[]
    prev=None
    seen=set()
    for r in rows(out/'fine-releases.csv'):
        v,idx=r['version'],r['checkpoint']
        prefix='x' if r['group']=='window' else 'f'
        for folder in ('off','per'):
            assert read_pair(cache,prefix+folder,'corpus.csv')==read_pair(cache,'xoff','corpus.csv')
        o,p,w=[json.loads(read_pair(cache,prefix+('off' if arm=='official' else 'per'),
                 idx+'-'+arm+'.json')) for arm in ('official','personal','withdrawn')]
        assert o==w and set(o)==set(p)
        loss={k for k in o if verify(o[k],p[k])}
        if prev is None:
            lost_start=loss
            ids=set(o)
            last_window=o
            interim=set()
        assert set(o)==ids
        changed=0
        for k in sorted(o):
            if prefix=='f':
                observations.append(dict(version=v,sha256=k,official=checksum(o[k]),
                    personal=checksum(p[k]),withdrawn_equal=1,faithful=int(k not in loss)))
            if not prev or o[k]==old[k]: continue
            kind,rules,num=event(old[k]['raw'],o[k]['raw'])
            usable=k not in lost_start and k not in old_loss
            details.append(dict(source=prev,version=v,sha256=k,kind=kind,rules=rules,
                first=int(k not in seen),changed_records=num,
                B2=merge(old[k]['raw'],prior[k]['raw'],o[k]['raw'],p[k]['raw']) if usable else 'na',
                B3=combine(merge(*(a['fields'][f] for a in (old[k],prior[k],o[k],p[k])))
                           for f in o[k]['fields']) if usable else 'na'))
            seen.add(k)
            changed+=1
            interim.add(k)
        reverted=''
        if prefix=='x':
            reverted=sum(o[k]==last_window[k] for k in interim)
            interim=set()
            last_window=o
        summary.append(dict(version=v,group=r['group'],changes=changed,inputs=len(ids),errors=0,
                     lost=len(loss),new_loss=len(loss-lost_start),recovered=len(lost_start-loss),
                     withdrawn=len(w),reverted_within_window=reverted))
        old,prior,prev,old_loss=o,p,v,loss
    for filename,items in [('fine-summary',summary),('fine-changes',details),('fine-extra',observations)]:
        write_csv(out/(filename+'.csv'),items)
    print([(r['version'],r['changes'],r['lost']) for r in summary])

if __name__=='__main__':
    cache=Path(sys.argv[1])
    out=Path(sys.argv[2]) if len(sys.argv)>2 else HERE/'x1'
    out.mkdir(exist_ok=True,parents=True)
    records=prepare(cache,out)
    for phase,folder in [('official','foff'),('personal','fper')]:
        for trial in (1,2):
            dest=cache/(folder+str(trial))
            if not dest.exists(): run(cache,dest,phase,records)
    analyze(cache,out)
