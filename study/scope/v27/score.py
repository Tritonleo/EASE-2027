"""Standard-library archive audit. --export refreshes only the derived pair and count CSVs."""
import csv,hashlib,io,json,sys
from collections import Counter
from pathlib import Path
V=Path(__file__).resolve().parent
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def trace(name):return [json.loads(x) for x in (V/name).read_bytes().splitlines()]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def render(name,rows):
    buf=io.StringIO(newline='')
    w=csv.DictWriter(buf,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    b=buf.getvalue().encode()
    if sys.argv[1:]==['--export']:(V/name).write_bytes(b)
    assert (V/name).read_bytes()==b,name

def archive():
    frame=[r for r in read(V.parent/'v23/frame.csv') if r['id']]
    patches=read(V/'patches.csv')
    assert len(frame)==48 and len({r['sha'] for r in frame})==len(patches)==26
    for p in patches:
        sub=[x for x in frame if x['sha']==p['commit']]
        assert '|'.join(x['id'] for x in sub)==p['aliases'] and p['id']==sub[0]['id']
        assert any(x['id']==p['source'] and x['repo']==p['repo'] for x in sub)
    rows=read(V/'screen.csv')
    assert [x['id'] for x in rows]==[r['id'] for r in patches]
    assert [x['id'] for x in rows if x['status']!='ok']==['X002']
    unique=[x for x in rows if x['status']=='ok' and not x['duplicate']]
    assert len(unique)==len({x['normalized'] for x in unique})==24
    assert sum(int(x['catch_files'])>0 for x in unique)==16
    assert {r['id']:r['duplicate'] for r in rows if r['duplicate']}=={'X047':'X044'}
    assert {r['id'] for r in read(V/'sources.csv')}=={'X001','X009','X016','X025','X044'}
    assert len(read(V/'historical.csv'))==33
    assert len(read(V/'deps.csv'))==len(read(V/'parent-types.csv'))==47
    manifest=read(V/'replication.csv')
    assert [r['file'] for r in manifest]==['build.csv','environment.json','observations.jsonl']
    for f in manifest:
        assert sha(V/f['file'])==f['normalized1']==f['normalized2']
        if f['file']!='observations.jsonl':assert f['normalized1']==f['first']==f['second']
        else:assert f['different_lines']=='16' and f['first']!=f['second']
    meta=json.loads((V/'environment.json').read_bytes())
    assert meta['node']=='v26.13.1'
    assert set(meta['files'])=={'inputs.md','protocol.md','build.py','observe.mjs','run.py'}
    for k,d in meta['files'].items():assert sha(V/k)==d
    builds={(x['site'],x['arm']):x for x in read(V/'build.csv')}
    assert len(builds)==24
    for k in ('X001','X009','X016','C016','X025','X044'):
        a,u,s,t=[builds[k,k2] for k2 in 'AUST']
        assert all(r['exit']=='0' and r['diagnostics']=='[]' for r in (a,s,t))
        assert u['exit']!='0' and any(e in u['diagnostics'] for e in ('TS2345','TS2571'))
        assert a['dts']==s['dts']==t['dts']==u['dts'] and int(a['dts_count'])>0
        assert s['js']==t['js']==u['js'] and (a['js']==s['js'])==(k=='C016')
    assert builds['X009','A']['dts_count']==builds['X009','A']['js_count']=='29'
    h,off,on=read(V/'switch.csv')
    assert h['exit']==off['exit']=='0' and on['diagnostics']==builds['X009','U']['diagnostics']
    assert h['ts']=='4.3.4' and on['ts']==off['ts']=='4.4.2'
    held=read(V/'test-audit.csv')
    assert len(held)==5 and all(r['direct_hits']=='0' for r in held)
    print('OK: 48 candidates, 26 commits, 24 distinct readable patches, 24 builds')
    return builds

def pairwise(builds):
    records=trace('observations.jsonl')
    assert len(records)==174
    pairs=[]
    methods=['success_check','branch','kind','endpoint','events','joint','callback_type','js_changed']
    for i in range(0,len(records),6):
        group=records[i:i+6]
        assert ''.join(x['arm'] for x in group)=='ASTTSA'
        for j,r in enumerate(group):
            assert r['repeat']==1+j//3 and r['order']==1+j%3
            assert r['site']==group[0]['site'] and r['input']==group[0]['input']
            assert dict(r,repeat=3-r['repeat'],order=4-r['order'])==group[5-j]
        a,s,t=group[:3]
        for f in ('branch','out','events'):assert s[f]==t[f]
        site,case=a['site'],a['input']
        # Successful values: JSON is unconstrained, X009 returns response objects in both
        # success cases, C016 is string|undefined, and all remaining functions return void.
        def fails_success(r):
            if r['branch']!='success' or site=='X001':return False
            if site=='X009':return r['out']['kind']!='Object'
            if site=='C016':return r['out']['kind'] not in ('string','undefined')
            return r['out']['kind']!='undefined'
        violation=any(fails_success(x) for x in [a,s])
        branch=a['branch']!=s['branch']
        kind=branch or a['out']['kind']!=s['out']['kind']
        endpoint=branch or a['out']!=s['out']
        events=a['events']!=s['events']
        callback=site=='X044' and any(row[0]['kind'] not in ('undefined','Error','SyntaxError')
                                     for x in [a,s] for row in x['events'])
        js=builds[site,'A']['js']!=builds[site,'S']['js']
        flags=[violation,branch,kind,endpoint,events,endpoint or events,callback,js]
        pairs.append(dict(project='X016' if site=='C016' else site,site=site,case=case,
                      scope='project' if site=='X009' else 'local',
                      extended=int(case in ('string','null','callback')),
                      A=a['branch']+'/'+a['out']['kind'],S=s['branch']+'/'+s['out']['kind'],
                      **dict(zip(methods,map(int,flags),strict=True))))
    assert len({(x['site'],x['case']) for x in pairs})==29
    assert Counter(x['site'] for x in pairs)==dict(X001=3,X009=11,X016=4,C016=3,X025=4,X044=4)
    assert sum(x['extended'] for x in pairs)==7
    render('pairs.csv',pairs)
    groups={'all':pairs,'ordinary':[x for x in pairs if not x['extended']],
            'extended':[x for x in pairs if x['extended']],
            'project':[x for x in pairs if x['site']=='X009'],
            'project_ordinary':[x for x in pairs if x['site']=='X009' and not x['extended']]}
    summary=[]
    gains=[]
    for name,rows in groups.items():
        # Post-hoc triage comparison. Seeing a difference or raising a warning
        # can flag a pair for review. Neither is a label for a wrong repair.
        def flagged(*flags):
            return {(r['project'],r['site'],r['case']) for r in rows if any(r[f] for f in flags)}
        joint=flagged('joint')
        assert joint==flagged('endpoint','events')
        assert flagged('branch')<=flagged('kind')<=flagged('endpoint')
        assert flagged('callback_type')<=flagged('events')
        for baseline in [('branch',),('kind',),('events',),('endpoint',),('endpoint','callback_type')]:
            base=flagged(*baseline)
            added=joint-base
            new_projects={x[0] for x in joint}-{x[0] for x in base}
            gains.append(dict(group=name,baseline='+'.join(baseline),n=len(rows),
                              baseline_hits=len(base),joint_hits=len(joint),both=len(base & joint),
                              only_baseline=len(base-joint),only_joint=len(added),
                              new_projects=len(new_projects),
                              added_pairs='|'.join(site+'/'+case for _,site,case in sorted(added))))
        for unit in ['input','project']:
            def count(flag):
                return len({(r['site'],r['case']) if unit=='input' else r['project']
                            for r in rows if flag is None or r[flag]})
            counts={k:count(k) for k in methods}
            summary.append(dict(group=name,unit=unit,n=count(None),**counts))
            print(name,unit,count(None),*(counts[k] for k in methods))
    render('counts.csv',summary)
    render('increments.csv',gains)
    return pairs

def posthoc(pairs):
    rec=trace('down.jsonl')
    assert len(rec)==16
    index={(r['sample'],r['arm'],r['repeat']):r for r in rec}
    for t in ('gateway','timeout','ok','identified'):
        a,b=[index[t,k,1] for k in 'AS']
        assert a['result']==b['result']==('propagated' if t=='identified' else 'completed')
        for x in [a,b]:assert dict(x,repeat=2)==index[t,x['arm'],2]
        if t in ['gateway','timeout']:
            x,y=a['logs'][0],b['logs'][0]
            assert x['code']==y['code']=='NETWORK_FAILURE' and x['level']==y['level']=='WARN'
            assert x['message']==y['origin']!=y['message'] and x['origin']==''
        else:assert not (a['logs'] or b['logs'])
    cb=read(V/'callback.csv')
    assert len(cb)==9
    for r in cb:
        assert r['decl']=='aec2d6430133cd9cd64ebc8b3a81549c4625239e'
        if r['arm']=='U':assert 'TS2345' in r['diagnostics'] and not r['events']
        else:
            expected={'ok':['data'],'broken':['SyntaxError'],'callback':['data','Error' if r['arm']=='A' else 'string']}
            assert r['diagnostics']=='[]' and json.loads(r['events'])==expected[r['case']]
    assert [(x['site'],x['case']) for x in pairs if x['callback_type']]==[('X044','callback')]
    print('OK: original logging code and declared callback type')

if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['--export']):raise RuntimeError('Use without -O, optional --export')
    posthoc(pairwise(archive()))
