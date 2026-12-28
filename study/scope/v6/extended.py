"""Post-hoc check of the explicit setting, independent of later engine versions."""
from registry import HERE,get,write,rows,digest
from history6 import directory,heads,utc,stamp,ensure,read
from literal import B,reader
from follow import diffs,tree
from cohort import config_name
from pathlib import Path
import json,sys

def discussion(cache,out):
    data=json.loads(get('https://api.github.com/repos/ember-template-lint/ember-template-lint/pulls/3025/comments?per_page=100',cache/'review3025.json'))
    pr=json.loads(get('https://api.github.com/repos/ember-template-lint/ember-template-lint/pulls/3025',cache/'pr'/'N03.json'))
    rows_out=[]
    for i in (1490249626,1491310830):
        x,=[r for r in data if r['id']==i]
        assert x['path']=='.prettierrc.cjs' and x['created_at']<pr['merged_at']
        rows_out.append(dict(link=x['html_url'],time=x['created_at'],path=x['path'],
            pr_opener=int(pr['user']['id']==x['user']['id']),reply_to=x.get('in_reply_to_id',''),
            body_sha256=digest(x['body'].encode())))
    write(out/'discussion.csv',rows_out)

def main(cache,out):
    k='N03';d=directory(cache,k)
    r=next(r for r in rows(HERE/'history.csv') if r['id']==k)
    repo=next(r['repo'] for r in rows(HERE/'selected.csv') if r['id']==k)
    rev=heads(d)
    idx=next(i for i,x in enumerate(rev) if x[1]==r['selected'])
    seq=list(reversed(rev[:idx+1]))
    chain=[h for t,h in seq]
    delta=diffs(d,chain)
    def relevant(n):return '/' not in n and config_name(n)
    def files(h):return {n:v for n,v in tree(d,h).items() if relevant(n)}
    m=files(chain[0]);snap=[];effective=stamp(r['time'])
    for t,h in seq:
        for n,(old,new) in delta.get(h,{}).items():
            if not relevant(n):continue
            assert m.get(n,'')==old
            if new:m[n]=new
            else:m.pop(n,None)
        effective=max(effective,t)
        snap.append((effective,h,m.copy()))
    assert m==files(chain[-1])
    ids={h for _,_,m in snap for h in m.values()}
    ensure(d,repo,ids)
    raw=read(d,ids)
    inspect=reader(cache/'b')
    result=[];last=None;lookup={}
    for j,(t,h,m) in enumerate(snap):
        if last==m:continue
        info,cfg=inspect(m,raw)
        row=dict(step=j,commit=h,time=utc(t),source=info['source'],setting=info['setting'],
                 config_oid=m.get(info['source'],''),declaration=info['dep'],manifest_oid=m.get('package.json',''))
        result.append(row)
        lookup[j]=row
        last=m
    write(out/'root-history.csv',result)
    report=[]
    for window in [30,365,'tip']:
        j=max(i for i,(t,h,m) in enumerate(snap) if window=='tip' or t<=snap[0][0]+window*86400)
        current=lookup[max(i for i in lookup if i<=j)]
        first=next((r['step'] for r in result if r['step']<=j and r['setting']!='es5'),'')
        report.append(dict(window=window,steps=j,last=chain[j],time=utc(snap[j][0]),
               setting=current['setting'],config_oid=current['config_oid'],first_non_es5_or_unknown=first))
    write(out/'long.csv',report)
    print(report)
    discussion(cache,out)

if __name__=='__main__':main(Path(sys.argv[1]),B)
