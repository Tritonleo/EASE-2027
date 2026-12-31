"""Validate archived P076 records. No Node, Git, remote API, or external libraries."""
from pathlib import Path
import csv
import json
import hashlib
import sys
import re
from collections import Counter

V=Path(__file__).resolve().parent
R=Path(sys.argv[1]) if len(sys.argv)>1 else V


def rows(name,base=V):
    with (base/name).open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test():
    e=json.loads((R/'environment.json').read_bytes())
    assert not any(e['permissions'].values()) and e['permissions']['net'] is False
    assert e['plan']==sha(V/'p076-plan.md') and e['caller']==sha(V/'caller.ts')
    assert e['node']=='v26.13.1'
    b={r['arm']:r for r in rows('build.csv',R)}
    assert len(b)==6
    actual=['A','S','T','H']
    for k in ('caller','declarations','signature'):
        assert len({b[a][k] for a in actual})==1 and b['A'][k]
    assert 'Promise<number>' in b['A']['signature']
    assert all(b[a]['exit']=='0' and b[a]['diagnostics']=='[]' for a in actual)
    assert all(b[a]['ts']=='4.5.2' for a in b if a!='H') and b['H']['ts']=='4.3.5'
    assert len({b[a]['src'] for a in 'ASTU'})==4
    assert b['H']['src']==b['Hnew']['src']
    for k in ('js','target_js'):
        assert b['U'][k]==b['S'][k]==b['T'][k]!=b['A'][k]
    for arm in ('U','Hnew'):
        assert b[arm]['exit']!='0'
        assert re.findall(r'src/environment.ts[^:]+: error TS(\d+)',b[arm]['diagnostics'])==['2345','2571']
    controls={(r['arm'],r['useUnknownInCatchVariables']):r for r in rows('option.csv',R)}
    assert len(controls)==4
    for arm,count in [('U','2'),('Hnew','6')]:
        yes,no=controls[arm,'true'],controls[arm,'false']
        assert yes['diagnostic_count']==count and yes['messages']==b[arm]['diagnostics']
        assert no['diagnostic_count']==no['exit']=='0' and no['messages']=='[]'
    logs=(R/'observations.jsonl').read_bytes()
    assert b'users' not in logs.lower() and b'ERR_ACCESS_DENIED' not in logs
    obs=[json.loads(x) for x in logs.splitlines()]
    pairs=rows('pairs.csv',R)
    assert len(obs)==16 and len(pairs)==2
    for i,case in enumerate(['missing','empty']):
        seen={}
        pair=pairs[i]
        assert pair['fixture']==case
        for j,arm in enumerate(actual+actual[::-1]):
            o=obs[i*8+j]
            assert (o['fixture'],o['arm'],o['repeat'],o['order'])==(case,arm,j//4+1,j%4+1)
            assert o['stderr']=='' and o['branch']==pair[arm] and o['kind']==pair[arm+'_kind']
            assert o['stdout'][-1].startswith('OBS ')
            original=json.loads(o['stdout'][-1][4:])
            assert original=={k:o[k] for k in ('fixture','expected','branch','kind','message','frames')}
            if j>=4:
                assert o['stdout']==seen[arm]
            seen[arm]=o['stdout']
            if case=='missing':
                assert o['stdout'][:-1]==['::warning::Error: '+o['expected']]
                if arm=='A':
                    assert (o['branch'],o['kind'],o['message'])==('rejected','Error',o['expected'])
                    assert o['frames'][0]=='at get repo'
                else:
                    assert (o['branch'],o['kind'])==('fulfilled','undefined')
            else:
                assert (o['branch'],o['kind'])==('rejected','Error')
                assert o['frames'][0]=='at Object.getAuthString' and len(o['stdout'])==1
                assert 'required' in o['message']
    assert len(rows('sources.csv'))==22 and len(rows('packages.csv'))==124
    assert len({r['sha256'] for r in rows('packages.csv')})==75
    original=rows('screen.csv',V.parent/'v20')
    prior=[x['id'] for x in original if x['status']=='eligible' and not x['review']]
    assert len(prior)==13 and prior==[r['id'] for r in rows('review.csv') if r['origin']=='V20']
    local=rows('local.csv')
    assert Counter(r['status'] for r in local)=={'checked':31,'missing':1}
    assert {r['id'] for r in local if r['hunks']!='0'}=={r['id'] for r in rows('review.csv') if r['origin']!='V20'}
    frame=rows('frame.csv')
    assert len(frame)==199 and sum(r['status']=='selected' for r in frame)==48
    print('PASS: six builds, four option controls, sixteen observations, three screening records')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use without -O')
    test()
