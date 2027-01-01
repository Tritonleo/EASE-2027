"""Read archived evidence only. With --export, regenerate the derived comparison tables."""
import csv
import hashlib
import io
import json
from pathlib import Path
import sys

V=Path(__file__).resolve().parent
V20,V21,V22,V23=[V.parent/('v'+str(i)) for i in range(20,24)]
ENTRY=['fetchJSON','fetchHTML','fetchPOST','fetchDELETE']
CORE=['string','object','ok','default','broken']
EXTRA=['null','false','zero','empty','error','undefined','after_string','after_object','after_null','service_error']
ALL=CORE+EXTRA
NORMAL=['ok','broken','service_error']
CANCEL=[x for x in ALL if x not in NORMAL]
ARMS=['A','S1','T1','F1','H','L']


def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))


def log(path):
    return [json.loads(x) for x in path.read_bytes().splitlines()]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def derived(name,rows):
    out=io.StringIO(newline='')
    w=csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    data=out.getvalue().encode()
    if sys.argv[1:]==['--export']:
        (V/name).write_bytes(data)
    assert data==(V/name).read_bytes(),name


def evidence():
    manifest=read(V/'replication.csv')
    files={'environment.json','observations.jsonl','later.jsonl','build.csv','caller.csv','consumer.csv',
           'state.csv','inventory.csv','timeline.csv',*(f'F{i}.diff' for i in range(1,5))}
    assert len(files)==len(manifest) and files=={r['file'] for r in manifest}
    for r in manifest:
        p=V/r['file']
        assert int(r['bytes'])==p.stat().st_size and digest(p)==r['trial1']==r['trial2'],p
    env=json.loads((V/'environment.json').read_bytes())
    assert set(env['permissions'])=={'fs.write','net','child','worker','addons','ffi'}
    assert env['node']=='v26.13.1' and not any(env['permissions'].values())
    assert set(env['files'])=={'protocol.md','observe.mjs','handler.txt'}
    assert all(digest(V/k)==v for k,v in env['files'].items())
    build={r['arm']:r for r in read(V/'build.csv')}
    assert len(build)==14
    for k,r in build.items():
        assert r['diagnostics']=='[]' and r['exit']=='0' and r['js_count']==r['declaration_count']=='53'
        if not k.startswith('F'):
            base,=[b for b in read(V22/'build.csv') if b['project']=='D015' and b['arm']==k]
            assert all(r[f]==base[f] for f in ('ts','source','js','declarations'))
    for i,entry in enumerate(ENTRY,1):
        a,s,t,f=[build[x] for x in ('A',f'S{i}',f'T{i}',f'F{i}')]
        assert s['declarations']==t['declarations']==f['declarations']
        assert (a['declarations']==f['declarations'])==(i!=2)==(a[entry]==f[entry])
        assert s['js']==t['js'] and len({a['js'],s['js'],f['js']})==3
    probes=read(V/'consumer.csv')
    for k in ['A','H']:
        ref,=[x for x in read(V20/'build.csv') if x['arm']==k]
        part=[x for x in probes if x['arm']==k]
        assert len(part)==11 and {x['trial'] for x in part}=={
            'request','default','string','object','null','false','zero','empty','error','undefined','read_reason'}
        for x in part:
            assert x['sample']==digest(V/'consumer.ts') and x['declaration']==ref['target_dts']
            expected={'request':'pass','default':'pass','read_reason':'TS2339'}
            assert x['result']==expected.get(x['trial'],'TS2554')
    inv=read(V/'inventory.csv')
    assert len(inv)==493 and all(x['available']=='1' for x in inv)
    docs=[x for x in inv if x['group'] in ('doc','test')]
    for category,counts in [('doc',(26,23,0)),('test',(31,0,1))]:
        chosen=[x for x in docs if x['group']==category]
        assert (len(chosen),sum(bool(x['helpers']) for x in chosen),sum(bool(x['aborts']) for x in chosen))==counts
    timeline=read(V/'timeline.csv')
    assert all(x['behavior']==x['dist_behavior'] for x in timeline)
    assert [x['behavior'] for i,x in enumerate(timeline) if not i or timeline[i-1]['behavior']!=x['behavior']]==[
        'read_message','error_only','wrap_string']
    assert all(x['behavior']=='wrap_string' for x in timeline if x['component'])
    calls=read(V21/'calls.csv')
    assert len(calls)==272
    only,=[x for x in calls if x['options']=='signal']
    assert any(x['blob']==only['blob'] and x['line']==only['line'] for x in read(V/'caller.csv'))
    a,=[x for x in timeline if x['commit'].startswith('cf29bf93')]
    pins=read(V21/'versions.csv')
    pin,=[x for x in pins if (x['fetch_js'],x['fetch_ts'])==(a['dist'],a['src'])]
    paths=read(V21/'paths.csv')
    assert pin['version']=='2.2.0'
    sites={(x['repo'],x['blob']) for x in paths if x['pin']==pin['pin']}
    direct=[c for c in calls if (c['repo'],c['blob']) in sites]
    assert len(direct)==29 and only not in direct
    target,=[x for x in paths if (x['repo'],x['blob'])==(only['repo'],only['blob'])]
    assert any(x['pin']==target['pin'] and x['version']=='2.4.27' for x in pins)
    print('OK: two independent runs, 14 builds, 22 caller checks, history and caller links')


def endpoint(row):
    return row['callback'],row['out']


def logs(row):
    return row['stdout'],row['stderr']


def label(row):
    out=row['out']
    return row['callback']+':'+(out['name'] or out['type'])+(':same' if out['sameReason'] else '')


def compare():
    raw=log(V/'observations.jsonl')
    later=log(V/'later.jsonl')
    assert len(raw)==330 and len(later)==30
    observed={}
    for row in raw+later:
        entry,trial,k,n=[row[z] for z in ('entry','trial','arm','repeat')]
        if entry=='native':
            seq=['native']
        elif k=='L':
            assert entry=='fetchJSON'
            seq=ALL
        else:
            i=ENTRY.index(entry)+1
            seq=['A',f'S{i}',f'T{i}',f'F{i}','H']
        assert n in (1,2) and (seq if n==1 else seq[::-1]).index(trial if k=='L' else k)+1==row['order']
        key=entry,trial,k,n
        assert key not in observed
        observed[key]=row
        if n==2:
            prev=observed[entry,trial,k,1]
            assert dict(prev,repeat=2,order=row['order'])==row
    old=[r for r in log(V22/'observations.jsonl') if r['project']=='D015']
    assert len(old)==160
    for r in old:
        curr=observed[r['entry'],r['case'],r['arm'],r['repeat']]
        assert endpoint(r)==endpoint(curr) and logs(r)==logs(curr)
    comparisons=[]
    json_rows={}
    for i,entry in enumerate(ENTRY,1):
        for trial in (ALL if i==1 else CORE):
            native=observed['native',trial,'native',1]
            keys=['A',f'S{i}',f'T{i}',f'F{i}','H']+(['L'] if i==1 else [])
            g={k[0]:observed[entry,trial,k,1] for k in keys}
            for z in g.values():
                assert z['signal']==native['signal']
            if trial in CANCEL:
                assert native['callback']=='rejected' and native['out']==native['signal']
                assert g['F']['callback']=='rejected' and g['F']['out']==native['signal']
            else:
                assert native['signal'] is None and endpoint(g['A'])==endpoint(g['F'])
            assert endpoint(g['S'])==endpoint(g['T'])==endpoint(g['H'])
            comparisons.append(dict(entry=entry,trial=trial,native=label(native),
                **{k:label(g[k]) if k in g else '' for k in 'ASTFHL'},
                AF_callback=int(g['A']['callback']==g['F']['callback']),
                AF_endpoint=int(endpoint(g['A'])==endpoint(g['F'])),AF_log=int(logs(g['A'])==logs(g['F']))))
            if i==1:
                json_rows[trial]=g
    assert len(comparisons)==30
    derived('pairs.csv',comparisons)
    metrics=[]
    for arm in ARMS:
        k=arm[0]
        metrics.append(dict(arm=arm,
            rejected_12=sum(json_rows[t][k]['callback']=='rejected' for t in CANCEL),
            same_reason_12=sum(json_rows[t][k]['callback']=='rejected' and json_rows[t][k]['out']['sameReason'] for t in CANCEL),
            controls_A_3=sum(endpoint(json_rows[t][k])==endpoint(json_rows[t]['A']) for t in NORMAL),
            **{key+'_'+ref+'_15':sum(fn(g[k])==fn(g[ref]) for g in json_rows.values())
               for ref in 'AH' for key,fn in [('endpoint',endpoint),('logs',logs)]}))
    derived('metrics.csv',metrics)
    print('OK: 360 raw observations, 160 matched V22 records, 30 comparisons')
    return json_rows


def states(g):
    data=read(V/'state.csv')
    previous=read(V21/'states.csv')
    assert len(data)==72 and len(previous)==20
    s={(r['arm'],r['input'],r['repeat']):r for r in data}
    assert len(s)==len(data)
    for r in previous:
        current=s[r['arm'],r['input'],'1']
        assert all(current[k]==v for k,v in r.items())
    for arm in ARMS:
        for trial in ['default','string','object','null','success','empty']:
            r=s[arm,trial,'1']
            assert dict(r,repeat='2')==s[arm,trial,'2']
            assert r['before']=='KEEP' and r['loading']=='0'
            if trial in ['success','empty']:
                assert r['library']=='fulfilled:data' and r['after']==('NEXT' if trial=='success' else '')
                assert r['same']=='0' and not r['error']
            else:
                ref=g['default' if trial=='default' else 'after_'+trial][arm[0]]
                assert r['library']==label(ref).removesuffix(':same')
                assert int(r['same'])==int(ref['out']['sameReason'])
                # Original API destructures fulfillment and rejects only Error objects.
                if ref['callback']=='fulfilled':
                    assert ref['out']['type']=='undefined'
                    expected_error='TypeError'
                else:
                    expected_error=ref['out']['name'] if ref['out']['error'] else ''
                assert r['error']==expected_error
                assert r['after']==('KEEP' if expected_error else '')
            assert r['action']=='item-search/load/'+('rejected' if r['error'] else 'resolved')
            assert int(r['cleared'])==int(not r['error'])
    for row in data:
        if row['input']=='null' and row['repeat']=='1':
            print('null',row['arm'],row['library'],row['error'] or '-',row['after'] or '[]')
    print('OK: 72 downstream observations, 20 V21 matches')
    # Explicit policy sensitivity, no weights. Exclude historical snapshots as candidates.
    profiles=[]
    for arm in ARMS[:4]:
        k=arm[0]
        rows=[s[arm,t,'1'] for t in ('default','string','object','null')]
        reject=all(g[t][k]['callback']=='rejected' for t in CANCEL)
        same=reject and all(g[t][k]['out']['sameReason'] for t in CANCEL)
        keep=all(x['after']=='KEEP' for x in rows)
        profiles.append(dict(arm=arm,
            default_matches_L=int(all(rows[0][f]==s['L','default','1'][f] for f in
                                      ('library','same','action','error','after','cleared','loading'))),
            controls_match_A=int(all(endpoint(g[t][k])==endpoint(g[t]['A']) for t in NORMAL)),
            match_H_15=int(all(endpoint(x[k])==endpoint(x['H']) for x in g.values())),
            reject_12=int(reject),same_reason_12=int(same),
            keep_4=int(keep),keep_without_typeerror_4=int(keep and all(x['error']!='TypeError' for x in rows)),
            transparent_and_keep=int(same and keep)))
    derived('policies.csv',profiles)


def backcheck(g):
    p=log(V22/'observations.jsonl')
    z=log(V23/'observations.jsonl')
    result=[]
    for k in 'ASTH':
        r,=[x for x in p if x['project']=='P308' and x['case']=='no-entry' and x['arm']==k and x['repeat']==1]
        t,=[x for x in z if x['fixture']=='missing' and x['arm']==k and x['repeat']==1]
        assert r['out']['payload']=='Error' and t['kind']==('Error' if k=='A' else 'undefined')
        assert r['callback']==t['branch']==('rejected' if k=='A' else 'fulfilled')
        result.append(dict(arm=k,P308=r['callback']+':'+r['out']['payload'],P076=t['branch']+':'+t['kind'],
                           D015_string=label(g['string'][k]),D015_null=label(g['null'][k])))
    result.append(dict(arm='F',P308='untested',P076='untested',D015_string=label(g['string']['F']),
                       D015_null=label(g['null']['F'])))
    derived('backcheck.csv',result)
    print('OK: previously studied P308 and P076 fixtures')


if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['--export']):
        raise RuntimeError('Run without -O, with optional --export')
    evidence()
    outcomes=compare()
    states(outcomes)
    backcheck(outcomes)
