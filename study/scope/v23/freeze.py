"""Apply the V23 eligibility order to a saved public metadata frame."""
import csv
from pathlib import Path
import sys

V = Path(__file__).resolve().parent


def read(file):
    with file.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def owner(row):
    return row['repo'].split('/')[0].lower()


past = {row['sha'] for row in read(V.parent/'v20/frame.csv')}
owners = {owner(r) for n in (10,11,12,14,17) for r in read(V.parent/f'v{n}/history.csv')}
owners.update(owner(r) for r in read(V.parent/'v20/selected.csv'))
seen=set()
out=[]
count=0
for r in sorted(read(V/'search.csv'),key=lambda r:(int(r['rank']),int(r['query']),r['sha'])):
    name = owner(r)
    if r['sha'] in past:
        status='prior_commit'
    elif name in owners:
        status='prior_owner'
    elif r['auto']=='1':
        status='auto'
    elif name in seen:
        status='same_owner'
    elif count>=48:
        status='limit'
    else:
        status='selected'
        seen.add(name)
        count+=1
    out.append(dict(**r,status=status,id=f'X{count:03}' if status=='selected' else ''))
with Path(sys.argv[1]).open('w',encoding='utf-8',newline='') as f:
    wr=csv.DictWriter(f,fieldnames=list(out[0]),lineterminator='\n')
    wr.writeheader()
    wr.writerows(out)
print('records',len(out),'selected',count)
