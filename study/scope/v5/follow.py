"""Scan all first-parent changes. Never carry an outdated formatter policy over censoring."""
from collections import defaultdict,Counter
from cohort import HERE,rows,write,tree,git,path,ensure,read,state,metadata,parallel,digest
from timeline import stamp
from pathlib import Path
import json,sys,re

DAYS=(1,7,30,365)

def diffs(d,chain):
    pairs=''.join(f'{b} {a}\n' for a,b in zip(chain,chain[1:]))
    out=defaultdict(dict)
    if not pairs:return out
    raw=git(d,'diff-tree','--stdin','-r','--no-renames','--no-abbrev','-z','--raw',send=pairs.encode())
    fields=iter(raw.split(b'\0'))
    for f in fields:
        if not f:continue
        if not f.startswith(b':'):
            h=f.decode()
            assert h in chain
            continue
        before,after,a,b,code=f[1:].split()
        n=next(fields).decode()
        if before in (b'100644',b'100755') or after in (b'100644',b'100755'):
            out[h][n]=(a.decode() if before in (b'100644',b'100755') else '',
                       b.decode() if after in (b'100644',b'100755') else '')
    return out

def snapshots(d,chain,keep):
    delta=diffs(d,chain)
    m=tree(d,chain[0])
    for i,h in enumerate(chain):
        if i:
            for n,(old,new) in delta[h].items():
                assert m.get(n,'')==old,(h,n)
                if new:m[n]=new
                else:m.pop(n,None)
        if i==len(chain)-1:assert m==tree(d,h)
        meta={n:m[n] for n in metadata(m)}
        yield (meta,{n:m.get(n,'') for n in keep})

def assess(cache,r,seq,files,arm):
    k=r['id'];d=path(cache,k)
    commits=[r['sha']]+[x['commit'] for x in seq]
    states=list(snapshots(d,commits,files))
    start=stamp(r['merged'])
    date=[r['merged']]+[x['available'] for x in seq]
    changes=[];steps=[];tail=None
    last=None
    # Fetch only metadata, in chronological chunks. Do not request future source texts.
    for i in range(0,len(states),64):
        chunk=states[i:i+64]
        ids={h for m,_ in chunk for h in m.values()}
        ensure(d,r['repo'],ids)
        data=read(d,ids)
        for j,(m,src) in enumerate(chunk,i):
            if j==0 or states[j-1][0]!=m:
                info,opt=state(m,data)
                if j==0:
                    assert info['version']==r['new_version'] and info['options']==r['new_options']
                why=''
                if not info['version']:why='version_unknown'
                elif info['version']!=r['new_version']:why='version_changed'
                elif info['nested']:why='nested_conflict'
                elif opt is None:why='config_unknown'
                changed=int(bool(last and not why and info['setting']!=last['setting']))
                changes.append(dict(arm=arm,id=k,step=j,commit=commits[j],time=date[j],version=info['version'],
                    source=info['source'],setting=info['setting'],options=info['options'],lock=info['lock'],
                    change=changed,stop=why))
                if why:
                    tail=(j,why)
                    break
                last=info
            steps.append((last,src))
        if tail:break
    windows=[];ends=[]
    for days in DAYS:
        cutoff=start+days*86400
        i=max(j for j,x in enumerate(date) if stamp(x)<=cutoff)
        lost=tail is not None and i>=tail[0]
        j=tail[0] if lost else i
        row=dict(arm=arm,id=k,days=days,step=j,commit=commits[j],time=date[j],state=tail[1] if lost else
                 ('no_activity' if not i else 'observed'),setting='',options='',same_as_upgrade='',missing_paths='')
        if not lost:
            info,source=steps[j]
            row.update(setting=info['setting'],options=info['options'],same_as_upgrade=sum(
                h==states[0][1][n] for n,h in source.items() if h),missing_paths=sum(not h for h in source.values()))
            ends.extend(dict(arm=arm,id=k,days=days,path=n,oid=h) for n,h in source.items())
        windows.append(row)
    print(k,len(changes),'cut',tail,'settings',sorted(set(x[0]['setting'] for x in steps)),flush=True)
    return changes,windows,ends

def main(cache,out):
    anchors={r['id']:r for r in rows(HERE/'anchors.csv')}
    cohorts={r['id']:r for r in rows(HERE/'cohort.csv')}
    files=defaultdict(list)
    for x in rows(HERE/'inputs.csv'):
        if x['status']=='used':files[x['id']].append(x['path'])
    branches=rows(HERE/'branches.csv')
    seq=defaultdict(list)
    for r in rows(HERE/'sequence.csv'):seq[r['id']].append(r)
    jobs=[];missing=[]
    def add(r,arm):
        k=r['id']
        if not int(r['found']):
            for days in DAYS:
                missing.append(dict(arm=arm,id=k,days=days,step='',commit='',time='',state='branch_unavailable',
                    setting='',options='',same_as_upgrade='',missing_paths=''))
            return
        assert int(r['in_window'])==len(seq[k])
        jobs.append({**anchors[k],**cohorts[k],'arm':arm})
    for r in branches:add(r,'primary')
    alt=rows(HERE/'alternate.csv')[0]
    if alt['found']=='1':
        assert not seq[alt['id']]
        if int(alt['in_window']):seq[alt['id']]=rows(HERE/'alternate-sequence.csv')
        add(alt,'alternate')
    done=parallel(jobs,lambda r:assess(cache,r,seq[r['id']],files[r['id']],r['arm']),workers=3)
    if len(done)!=len(jobs):raise RuntimeError('Missing follow-up data')
    changes,windows,ends=([x for batch in parts for x in batch] for parts in zip(*done))
    windows+=missing
    write(out/'events.csv',changes)
    write(out/'windows.csv',sorted(windows,key=lambda r:(r['arm'],r['id'],r['days'])))
    write(out/'window-files.csv',ends)
    print('mode switches',sum(r['change'] for r in changes),'options changed',
          {r['id'] for r in changes if not r['stop'] and r['options']!=cohorts[r['id']]['new_options']})
    print(Counter((r['days'],r['state']) for r in windows if r['arm']=='primary'))

if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
