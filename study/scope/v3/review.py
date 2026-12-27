"""Create two standalone review forms. No web requests, labels or assignments to reviewers."""
from pathlib import Path
import sys
import json
from distfiles import HERE,rows,digest,write_csv

def mapping(slot):
    frame=[r for r in rows(HERE/'frame.csv') if r['selection']=='selected']
    ordered=sorted(frame,key=lambda x:digest(f"v3-review|{slot}|{x['mask']}".encode()))
    return {f'{slot}{i:02d}':r for i,r in enumerate(ordered,1)}

def render(cache,dest):
    dest.mkdir(exist_ok=True,parents=True)
    packet=json.loads((cache/'packet.json').read_bytes())
    template=(HERE/'review.html.in').read_text(encoding='utf8')
    for slot in ('A','B'):
        cases=[]
        for token,row in mapping(slot).items():
            text=packet[row['id']]
            assert digest(json.dumps(text,sort_keys=True).encode())==row['text_sha256']
            cases.append(dict(token=token,**text))
        encoded=json.dumps(cases,ensure_ascii=True).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
        page=template.replace('@@SLOT@@',slot).replace('@@PACKET@@',encoded)
        (dest/f'Ruff-review-{slot}.html').write_bytes(page.encode())

def translate(form,slot):
    data=json.loads(form.read_bytes())
    assignments=mapping(slot)
    assert data['study']=='v3A' and data['slot']==slot
    assert set(data['entries'])==set(assignments)
    mapped={}
    for token,row in assignments.items():
        x=data['entries'][token]
        if x['label'] not in ['out','one','old','pair','unclear'] or not x['why'].strip():
            raise ValueError('incomplete '+token)
        if x['label']=='pair' and not all(x[k].strip() for k in ('left','right','boundary')):
            raise ValueError('missing rule or separating condition '+token)
        mapped[row['id']]=x['label']
    return mapped

def compare(a,b,out):
    left,right=translate(a,'A'),translate(b,'B')
    records=[dict(id=k,first=left[k],second=right[k],same=int(left[k]==right[k]),
                  both_pair=int(left[k]==right[k]=='pair')) for k in sorted(left)]
    write_csv(out,records)
    print('Initial agreement',sum(x['same'] for x in records),'of',len(records))
    print('Two pair nominations',sum(x['both_pair'] for x in records),'- compare reasons separately')

if __name__=='__main__':
    if sys.argv[1]=='build': render(Path(sys.argv[2]),Path(sys.argv[3]))
    elif sys.argv[1]=='compare': compare(*map(Path,sys.argv[2:]))
    else: raise ValueError('build or compare')
