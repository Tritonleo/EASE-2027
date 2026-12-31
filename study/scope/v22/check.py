"""No project execution. Check the raw archive against V16/V20."""
import csv
import json
import hashlib
from pathlib import Path
import sys
from collections import defaultdict

V = Path(__file__).resolve().parent
data = Path(sys.argv[1]) if len(sys.argv)>1 else V


def logs(folder):
    return [json.loads(r) for r in (folder/'observations.jsonl').read_bytes().splitlines()]


def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def test():
    env = json.loads((data/'environment.json').read_bytes())
    assert env['protocol']==hashlib.sha256((V/'protocol.md').read_bytes()).hexdigest()
    assert not any(env['permissions'].values())
    b = {(r['project'],r['arm']):r for r in rows(data/'build.csv')}
    assert len(b)==20 and 'TS2740' in b['P308','E']['diagnostics']
    old = {}
    for x in logs(V.parent/'v16'):
        old['P308',x['case'],x['repeat'],x['arm']] = (x['branch'],dict(message=x['message'],payload=x['payload']),x['stdout'],x['stderr'])
    for x in logs(V.parent/'v20'):
        if x['arm']!='native':
            old[x['entry'],x['input'],x['round'],x['arm']] = tuple(x[k] for k in ('callback','out','stdout','stderr'))
    assert len(old)==144
    traces = logs(data)
    pairs = rows(data/'pairs.csv')
    assert len(pairs)==24 and len(traces)==192
    expected = defaultdict(int)
    seen = set()
    for i,p in enumerate(pairs):
        project,t=p['project'],p['T_arm']
        s,u='S'+t[1:],'U'+t[1:]
        a,st,ty,un=[b[project,k] for k in ('A',s,t,u)]
        assert all(r['diagnostics']=='[]' and r['exit']=='0' for r in [a,st,ty])
        assert un['exit']!='0' and un['diagnostics']!='[]'
        assert ty['js']==st['js']==un['js']!=a['js']
        assert st['declarations']==ty['declarations']
        assert (a['declarations']==ty['declarations'])==(t!='T2')==(p['decl_AT']=='1')
        assert p['js_TS']==p['js_TU']==p['match_TS']==p['match_TH']=='1' and p['js_AT']=='0'
        part=traces[i*8:i*8+8]
        assert [x['arm'] for x in part]==['A',s,t,'H','H',t,s,'A']
        for j,r in enumerate(part):
            assert (r['project'],r['case'],r['entry'])==(project,p['case'],p['entry'])
            assert (r['repeat'],r['order'])==(1+j//4,1+j%4)
            key=(project if project=='P308' else p['entry'],p['case'],r['repeat'],s if r['arm']==t else r['arm'])
            assert old[key]==tuple(r[k] for k in ('callback','out','stdout','stderr')),key
            assert r['callback']==p[r['arm'][0]]
            if r['arm']!=t:
                assert key not in seen
                seen.add(key)
        assert part[2]['out']==part[3]['out']
        assert p['T']==p['H']==p['S']
        assert int(p['diff_AT'])==int(p['A']!=p['T'])
        expected[project,t]+=int(p['diff_AT'])
    assert seen==set(old)
    assert expected=={('P308','T'):3,**{('D015',f'T{n}'):2 for n in range(1,5)}}
    print('PASS: 144 original observations, 48 new assertion observations, 24 pairs and 20 builds')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use without -O')
    test()
