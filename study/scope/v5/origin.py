"""Describe the account type of the PR opener, not the identity or intention of the merger."""
from frame import HERE,get,rows,write
from pathlib import Path
import json,sys

def main(cache,out):
    groups={r['id']:r['group'] for r in rows(HERE/'cohort.csv')}
    table=[]
    for r in rows(HERE/'anchors.csv'):
        k=r['id']
        p=json.loads(get(f"https://api.github.com/repos/{r['repo']}/pulls/{r['number']}",cache/'pulls'/f'{k}.json'))
        assert p['merge_commit_sha']==r['sha'] and str(p['base']['repo']['id'])==r['repository_id']
        table.append(dict(id=k,opener_type=p['user']['type'],group=groups[k]))
    write(out/'origin.csv',table)

if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
