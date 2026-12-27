"""Compare the two X1 repetitions, then archive only hashes and derived facts."""
import json
import sys
from pathlib import Path
from collections import Counter
from xml.etree import ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit import combine,merge,equal
from assets import HERE,rows,write_csv,digest,releases

def checksum(ob):
    return digest(json.dumps(ob,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode())

def read_pair(cache,folder,file):
    a,b=[(cache/(folder+str(i))/file).read_bytes() for i in [1,2]]
    assert a==b, file
    return a

def event(old,new):
    a=Counter(map(tuple,old))
    b=Counter(map(tuple,new))
    changed=list((a-b).elements())+list((b-a).elements())
    kind='message' if [x[:4] for x in old]==[x[:4] for x in new] else 'structure'
    return kind,'|'.join(sorted({str(x[3]) for x in changed})),sum((b-a).values())

def verify(official,person):
    # Independently compare native diagnostics to XML attributes, including nullable rule identifiers.
    tree=ET.fromstring(person['raw'])
    assert tree.tag=='checkstyle' and len(tree)==1 and tree[0].get('name')=='input.yaml'
    assert len(tree[0])==len(official['raw'])
    lost=0
    for tag,original in zip(tree[0],official['raw']):
        line,col,level,rule,desc=original
        assert tag.tag=='error' and tag.get('line')==str(line) and tag.get('column')==str(col)
        assert tag.get('severity')==level and tag.get('message')==desc
        if rule is None and tag.get('source')=='yamllint.None':
            lost+=1
        else:
            assert rule is not None and tag.get('source')=='yamllint.'+rule
    assert (lost==0)==person['fields']['faithful']
    assert (lost==0)==(person['fields']['diagnostics']==official['raw'])
    return lost

def run(cache,out):
    corpus=read_pair(cache,'xoff','corpus.csv')
    assert corpus==read_pair(cache,'xper','corpus.csv')
    (out/'corpus.csv').write_bytes(corpus)
    ids=sorted(r['sha256'] for r in rows(out/'corpus.csv') if r['status']=='include')
    assert ids==sorted(set(ids))
    findings,summary,changed,losses=[],[],[],[]
    prev=None
    seen=set()
    lost_start=set()
    for row in releases():
        if row['project']!='yamllint': continue
        version,idx=row['version'],row['checkpoint']
        o,p,w=[json.loads(read_pair(cache,'xoff' if arm=='official' else 'xper',idx+'-'+arm+'.json'))
               for arm in ('official','personal','withdrawn')]
        assert sorted(o)==ids and sorted(p)==ids and w==o
        totals=Counter()
        for k in ids:
            assert 'error' not in o[k] and 'error' not in p[k]
            lost=verify(o[k],p[k])
            if lost:
                losses.append(dict(version=version,sha256=k,reason='null_rule_to_string',count=lost))
                if prev is None: lost_start.add(k)
            totals['loss']+=bool(lost)
            obs=dict(version=version,sha256=k,official=checksum(o[k]),personal=checksum(p[k]),
                     withdrawn_equal=1,faithful=int(not lost))
            b2=b3='na'
            state='baseline'
            if prev:
                state='start_failed' if k in lost_start else 'eligible'
                if state=='eligible':
                    b2=merge(old[k]['raw'],prior[k]['raw'],o[k]['raw'],p[k]['raw'])
                    b3=combine(merge(*[j['fields'][f] for j in (old[k],prior[k],o[k],p[k])])
                               for f in o[k]['fields'])
                    totals['eligible']+=1
                    totals['review2']+=b2=='review'
                    totals['pass3']+=b3=='pass'
                if old[k]!=o[k]:
                    kind,rules,n=event(old[k]['raw'],o[k]['raw'])
                    changed.append(dict(source=prev,version=version,sha256=k,first=int(k not in seen),
                                kind=kind,rules=rules,changed_records=n,state=state,B2=b2,B3=b3,
                                keep_previous_satisfies_both=int(prior[k]['fields']['format']=='checkstyle'
                                      and prior[k]['fields']['diagnostics']==o[k]['raw']),
                                new_official_satisfies_both=int(o[k]['fields']['format']=='checkstyle'),
                                candidate_satisfies_both=int(p[k]['fields']['format']=='checkstyle' and not lost)))
                    seen.add(k)
                    totals['changed']+=1
                    totals['records']+=n
            findings.append(dict(**obs,state=state,B2=b2,B3=b3))
        summary.append(dict(version=version,inputs=len(ids),errors=0,withdrawn_equal=len(ids),
             faithful=len(ids)-totals['loss'],loss=totals['loss'],eligible=totals['eligible'],
             changed=totals['changed'],records=totals['records'],B2_review=totals['review2'],
             B3_pass=totals['pass3']))
        prev,old,prior=version,o,p
    for name,items in [('observations',findings),('changes',changed),('losses',losses),('summary',summary)]:
        write_csv(out/(name+'.csv'),items)
    print(*summary,sep='\n')

if __name__=='__main__':
    out=Path(sys.argv[2]) if len(sys.argv)>2 else HERE/'x1'
    out.mkdir(exist_ok=True,parents=True)
    run(Path(sys.argv[1]),out)
