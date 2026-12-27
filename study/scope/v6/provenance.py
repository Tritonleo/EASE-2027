"""Classify GitHub PR metadata, without attributing intent or executing any project commands."""
from pair6 import HERE,chosen,rows,write
from registry import get
from pathlib import Path
import json,sys

def link(cache,r,parents):
    k=r['id'];h=r['selected'];project=r['repo']
    row=dict(id=k,commit=h,parents=parents,shape='merge' if int(parents)>1 else 'single_parent',
             status='',number='',opener='',merged_at='',count='',additional='')
    base=f'https://api.github.com/repos/{project}'
    try:
        pulls=json.loads(get(base+f'/commits/{h}/pulls?per_page=100',cache/'association'/(k+'.json')))
        matches=[p for p in pulls if p['merged_at'] and p['merge_commit_sha']==h and
                 str(p['base']['repo']['id'])==r['repository_id']]
        if len(matches)!=1:
            return dict(row,status='ambiguous' if len(matches)>1 or len(pulls)>=100 else
                        'associated_not_merge' if pulls else 'no_association')
        p=matches[0]
        row.update(status='linked',number=p['number'],opener=(p.get('user') or {}).get('type','unknown'),merged_at=p['merged_at'])
        doc=json.loads(get(base+f"/pulls/{p['number']}",cache/'pr'/(k+'.json')))
        assert doc['merge_commit_sha']==h and (doc.get('user') or {}).get('type','unknown')==row['opener']
        row.update(count=doc['commits'],additional=max(0,doc['commits']-1))
    except OSError as e:
        row['status']=('detail_' if row['number'] else 'association_')+str(e)
    return row

def main(cache,out):
    n={r['id']:r['parents'] for r in rows(HERE/'transitions.csv') if r['state']=='verified'}
    data=[]
    for r in chosen():
        x=link(cache,r,n[r['id']])
        print(x['id'],x['status'],x['opener'],flush=True)
        data.append(x)
        if '403' in x['status'] or '429' in x['status']:raise RuntimeError('Wait for quota reset and retry.')
    write(out/'provenance.csv',data)

if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
