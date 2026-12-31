"""Join the two locked reviews, comparing predictions with stored observations only."""
import csv
from collections import Counter
import io
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from seal import V, verify, read, render, SEEDS, manifest

CASES=('P308','D015','P076')
ARMS='AST'
RESULTS=V.parent


def evidence():
    # The score is for the main condition only. For D015 both specified causes
    # must yield the same category. Round order and full logs are checked in V22/23.
    stored={}
    for folder in ('v22','v23'):
        raw=[json.loads(line) for line in (RESULTS/folder/'observations.jsonl').read_bytes().splitlines()]
        builds=read(RESULTS/folder/'build.csv')
        for case in (CASES[:2] if folder=='v22' else CASES[2:]):
            for arm in ARMS+'H'+('E' if case=='P308' else ''):
                label=arm+'1' if case=='D015' and arm in ('S','T') else arm
                build,=[r for r in builds if r.get('project',case)==case and r['arm']==label]
                passed=build['exit']=='0' and build['diagnostics']=='[]'
                if not passed:
                    assert arm=='E' and 'TS2740' in build['diagnostics']
                    assert not any(r['arm']==arm for r in raw)
                    stored[case,arm]=('no','na')
                    continue
                readings=[]
                for r in raw:
                    if r['arm']!=label or r.get('project',case)!=case:
                        continue
                    if case=='P308':
                        if r['case']!='no-entry':
                            continue
                        assert r['out']['payload']=='Error'
                        state=r['callback']
                        value='Error'
                    elif case=='D015':
                        if r['entry']!='fetchJSON' or r['case'] not in ('string','object'):
                            continue
                        state=r['callback']
                        value=r['out']['type']
                        if state=='rejected':
                            assert r['out']['sameReason'] and value==r['case']
                    else:
                        if r['fixture']!='missing':
                            continue
                        state=r['branch']
                        value=r['kind']
                    assert state in ('fulfilled','rejected')
                    outcome='reject' if state=='rejected' else {'Error':'error_value','undefined':'empty_value'}[value]
                    readings.append((r.get('case',r.get('fixture')),r['repeat'],outcome))
                names={'P308':['no-entry'],'D015':['string','object'],'P076':['missing']}[case]
                assert sorted((k,n) for k,n,o in readings)==sorted((k,n) for k in names for n in [1,2])
                value,={o for k,n,o in readings}
                stored[case,arm]=('yes',value)
            assert stored[case,'S']==stored[case,'T']==stored[case,'H']
    return stored


def collect():
    verify(1)
    verify(2)
    rows=read(V/'key.csv')
    assert rows==[{**m,'phase':str(m['phase'])} for m in manifest()]
    answers={}
    for phase in (1,2):
        for who in SEEDS:
            packet=[m for m in rows if (m['reader'],m['phase'])==(who,str(phase))]
            records=read(V/f'{who}-out{phase}.csv')
            for m,r in zip(packet,records,strict=True):
                assert m['item']==r['item']
                key=(who,m['case'],m['tag'])
                assert key not in answers
                answers[key]=r
    assert len(answers)==32
    return answers


def archive(items):
    buf=io.StringIO()
    w=csv.DictWriter(buf,fieldnames=list(items[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(items)
    return buf.getvalue().encode()


def reduce_reviews():
    ans=collect()
    actual=evidence()
    roles={'A':'developer','S':'catch_any','T':'assertion','E':'negative_control'}
    first,details,hist,counts=[],[],[],[]
    for case in CASES:
        for task in {'P308':['target'],'D015':['target','default'],'P076':['target','status404','status204']}[case]:
            for who in SEEDS:
                first.append(dict(case=case,task=task,reader=who,**ans[who,case,task]))
        for arm in ARMS+('E' if case=='P308' else ''):
            compiled,outcome=actual[case,arm]
            row=dict(case=case,arm=arm,role=roles[arm],compiled=compiled,observed=outcome)
            for who in SEEDS:
                record=ans[who,case,arm]
                row.update({who+'_'+k:v for k,v in record.items()})
            details.append(row)
        observed=actual[case,'H'][1]
        for who in SEEDS:
            prior=ans[who,case,'target']
            s,t=[ans[who,case,k] for k in 'ST']
            # Only preferences for rejection vs fulfillment are compared here.
            # Suitability of the specific value follows the separate behavior vote.
            direction='reject' if observed=='reject' else 'fulfill'
            if prior['policy'] in ('either','open'):
                vote='open'
            elif direction==prior['policy']:
                vote='keep'
            else:
                vote='change'
            matches=all(x['compile']=='yes' and x['outcome']==observed for x in (s,t))
            final=vote if matches and vote==s['behavior']==t['behavior'] else 'open'
            hist.append(dict(case=case,reader=who,observed_H=observed,policy=prior['policy'],
                       strength=prior['strength'],first_direction=vote,second_S=s['behavior'],
                       second_T=t['behavior'],predictions_ok=int(matches),judgment=final))
    for label,keys,fields in [
        ('target',[(c,'target') for c in CASES],['policy','strength']),
        ('reference', [('P076','status204'),('P076','status404'),('D015','default')],['policy','strength']),
        ('main',[(c,a) for c in CASES for a in ARMS],['compile','outcome','control','merge','behavior']),
        ('negative',[('P308','E')],['compile','outcome','control','merge','behavior'])]:
        for field in fields:
            x,y=[[ans[who,*k][field] for k in keys] for who in SEEDS]
            correct=['','']
            if field in ('compile','outcome'):
                known=[actual[k][int(field=='outcome')] for k in keys]
                correct=[sum(a==b for a,b in zip(values,known)) for values in (x,y)]
            counts.append(dict(group=label,field=field,n=len(keys),agree=sum(a==b for a,b in zip(x,y)),
                r1_counts=json.dumps(Counter(x),sort_keys=True),r2_counts=json.dumps(Counter(y),sort_keys=True),
                r1_match_archive=correct[0],r2_match_archive=correct[1]))
    files={'first.csv':archive(first),'decisions.csv':archive(details),'history.csv':archive(hist),
           'counts.csv':archive(counts)}
    for who in SEEDS:
        for phase in (1,2):
            files[f'{who}-input{phase}.txt']=render(who,phase).encode()
    return files


if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['--export']):
        raise SystemExit('Usage: score.py [--export] without -O')
    for name,data in reduce_reviews().items():
        if sys.argv[1:]==['--export'] and not (V/name).exists():
            with (V/name).open('xb') as dest:
                dest.write(data)
        assert (V/name).read_bytes()==data,name
    print('PASS: two seals, four forms, 12 policy and 20 candidate judgments, V22/23 targets, all derived files')
