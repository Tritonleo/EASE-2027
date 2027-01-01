"""Offline recheck of V28. No checkout, Node or package download required."""
import hashlib,json,sys
from pathlib import Path
V=Path(__file__).resolve().parent
sys.path.insert(0,str(V))
from predict import read,dump,forecast,sha
def table(name):return read(V/(name+'.csv'))
def save(name,data):
    p=V/(name+'.csv')
    x=dump(data)
    if sys.argv[1:]==['--export']:p.write_bytes(x)
    assert p.read_bytes()==x,p
def unique(rows,key='key'):
    result={r[key]:r for r in rows}
    assert len(rows)==len(result)
    return result
def records(name,n):
    items=[json.loads(x) for x in (V/(name+'.jsonl')).read_bytes().splitlines()]
    assert len(items)==2*n
    assert all(a['repeat']==1 and dict(a,repeat=2)==b for a,b in zip(items[:n],reversed(items[n:]),strict=True))
    return unique(items[:n])
def audit_builds():
    for f,h in json.loads((V/'environment.json').read_bytes())['files'].items():assert sha(V/f)==h
    builds=unique(table('build'))
    module=unique(table('modules'))
    rebuild=unique(table('rebuild'))
    assert (len(builds),len(module),len(rebuild))==(39,10,20)
    for key,r in builds.items():
        assert r['exit']=='2' and 'TS2741' in r['diagnostics']
        assert ('TS2571' in r['diagnostics'])==(r['arm']=='U' and r['unknown']=='1' and r['ts']!='4.3.4')
        if r['arm']!='U':assert r['dts']==builds[key[:-1]+'U']['dts']
    for data in [module,rebuild]:
        for k,b in data.items():
            assert ('TS2571' in b['diagnostics'])==k.endswith('-U')
            assert (b['exit']=='0' and b['diagnostics']=='[]')==(not k.endswith('-U'))
            if data is rebuild:
                assert b['compiler']==builds[k]['compiler'] and b['source']==builds[k]['source']
                assert b['dts_count']=='24' and b['js_count']=='25'
            by={arm:data[k[:-1]+arm] for arm in 'UASTG'}
            assert len({v['dts' if data is rebuild else 'd.ts'] for v in by.values()})==1
            assert len({v['js'] for v in by.values()})==3
            assert by['U']['js']==by['S']['js']==by['T']['js']
    packs={(r['version'],r['path']):r['sha256'] for r in table('packages')}
    assert len({h for (v,p),h in packs.items() if p.endswith('.d.ts') and p.startswith('dist/')})==1
    prod={p for v,p in packs if p.startswith('src/')}
    assert {p for p in prod if packs['1.0.0',p]!=packs['1.0.1',p]}=={'src/evaluator/constantEvaluate.ts'}
    assert packs['1.0.0','src/evaluator/constantEvaluate.ts']==builds['ts442-ES5-A']['source']
    trace=table('trace')
    assert len(trace)==2
    for t in trace:
        assert t['source']==packs['1.0.0','dist/'+t['entry']] and t['case']=='e03'
        assert (t['name'],t['constructorName'],t['base'],t['sub'])==('ConstantEvaluateError','Error','True','False')
    print('OK: 39 original builds, 10 module checks, 20 release source builds, 2 bundle traces')
    return packs,rebuild
def evaluate():
    packs,rebuild=audit_builds()
    smoke=table('smoke')
    assert {(x['version'],x['loader']) for x in smoke}=={(v,k) for v in ['1.0.0','1.0.1'] for k in ['require','import']}
    for x in smoke:
        assert json.loads(x['observed'])==({'error':'ConstantEvaluateError','message':'cannot constant evaluate'}
                 if x['version']=='1.0.0' else {'result':['a','c']})
    modes=table('modes')
    assert len(modes)==64
    for i in range(0,64,8):
        part=modes[i:i+8]
        assert all(dict(x,repeat='2')==y for x,y in zip(part[:4],part[4:][::-1]))
        assert [x['id'] for x in part[:4]]==['p27','p28','p29','p30']
        normal=('throw','GroqQueryError','Undefined function: changedOnly')
        valid=('tree','','')
        broken=('throw','ConstantEvaluateError','cannot constant evaluate')
        assert [(x['status'],x['name'],x['message']) for x in part[:4]]==[normal,valid]+(
            [broken,broken] if part[0]['key'].endswith('-A') else [normal,valid])
    assert forecast(V)==(V/'predictions.csv').read_bytes()
    assert sha(V/'predictions.csv')=='c79f14657b20431e306e4be9897af0e1fe6137cf22147e6fa668cd5160ed0d54'
    cases=unique(table('cases'),'id')
    assert len(cases)==55 and len({c['query_sha'] for c in cases.values()})==41
    assert unique(table('retained'),'id').keys()==cases.keys()
    raw=records('holdout',32)
    release=records('release',24)
    assert {m['key'] for m in modes}==release.keys()-rebuild.keys()
    visible=records('visible',32)
    assert visible.keys()==raw.keys()
    detail=[]
    for scope,obs in [('initial',raw),('release',release)]:
        for k,r in obs.items():
            assert r['total']==len(cases)
            failed=unique(r['failures'],'id')
            assert failed.keys()<=cases.keys()
            for f in failed.values():
                assert not f['pass'] and f['phase']=='parse'
                assert f['error']=={'name':'ConstantEvaluateError','message':'cannot constant evaluate'}
            if scope=='initial':
                passed=unique(r['expected_errors'],'id')
                assert not (passed.keys() & failed.keys()) and all(x['pass'] for x in passed.values())
                decoded=[failed.get(t) or passed.get(t) or {'id':t,'pass':True,'phase':ph}
                        for t,ph in zip(cases,r['phases'],strict=True)]
                assert hashlib.sha256(json.dumps(decoded,sort_keys=True,separators=(',',':')).encode()).hexdigest()==r['summary']
            else:
                if k in rebuild:
                    assert r['js']==rebuild[k]['js'] and rebuild[k]['exit']=='0'
                    ref=k
                else:
                    v,f,arm=k.split('-')
                    if arm in ['A','published']:
                        entry={'esm':'1.esm.mjs','umd':'1.umd.cjs'}[f]
                        assert r['js']==packs[v,'dist/'+entry]
                    ref='ts442-ES5-'+('S' if arm in ('ST','published') else arm)
                assert r['visible']==visible[ref]['rows'] and r['summary']==raw[ref]['summary']
                assert r['failures']==raw[ref]['failures']
            for condition,field in [('all',None),('without_product','close'),('without_type','same_type')]:
                chosen=[t for t in cases if field is None or cases[t][field]=='0']
                bad=[t for t in chosen if t in failed]
                count=lambda ids:len({cases[t]['query_sha'] for t in ids})
                detail.append(dict(stage=scope,key=k,subset=condition,n=len(chosen),queries=count(chosen),
                    failed=len(bad),failed_queries=count(bad),ids='|'.join(bad)))
    save('checks',detail)
    groups={}
    for p in table('predictions'):
        g=groups.setdefault((p['ts'],p['target']),{})
        if p['js'] in g:
            other=g[p['js']]
            assert p['arm']=='T' and other['arm']=='S'
            assert raw[p['key']]['summary']==raw[other['key']]['summary']
            assert all(p[f]==other[f] for f in p if f not in ['arm','key'])
        else:g[p['js']]=p
    scores=[]
    for (ts,target),group in groups.items():
        assert len(group)==3
        label=lambda p:'ST' if p['arm']=='S' else p['arm']
        observed={label(p) for p in group.values() if raw[p['key']]['failures']}
        for method in ['success_type','deviate_A','deviate_U','example','contract']:
            rejected={label(p) for p in group.values() if int(p[method])}
            ids=lambda all_ids:'|'.join(sorted(all_ids))
            scores.append(dict(ts=ts,target=target,method=method,groups=len(group),
                failing=ids(observed),reject=ids(rejected),caught=len(rejected&observed),
                false_reject=len(rejected-observed),missed=len(observed-rejected)))
    save('methods',scores)
    for r in scores[:5]:print(r['target'],r['method'],r['caught'],r['false_reject'],r['missed'])
    for r in detail:
        if r['key']=='1.0.0-umd-A':print(r['subset'],r['failed'],r['n'],r['failed_queries'])
    print('OK: predictions, two orders, release and source results, derived tables')
if __name__=='__main__':
    if not __debug__ or sys.argv[1:] not in ([],['--export']):raise RuntimeError()
    evaluate()
