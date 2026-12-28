"""Mechanism checks only. No generated inputs or V10 projects in the held-out results."""
from predict11 import *

def mechanisms(cache,ver):
    library='''import type {Fault as Remote} from 'vendor-types';
export function typed(name: string, x: Remote) {}
export function generic<T>(x:T) {}
export function plain(x:unknown) {}
export function local(x: Error) {}
export function opt(x:import("vendor-types").Fault) {}'''
    main='''import {typed,generic,plain,local,opt} from './lib';
try {} catch (x) { typed('log',x); }
try {} catch (x) { generic(x); }
try {} catch (x) { plain(x); }
try {} catch (x) { local(x); }
try {} catch (x) { opt(x); }
try {} catch (x) { { const x:any={};typed('log',x); } }
try {} catch (x) { const copy=x;typed('log',copy); }
try {} catch (x) { x.message; }'''
    config='{"compilerOptions":{"strict":true,"moduleResolution":"node","target":"es2018"}}'
    inputs={'main.ts':main,'lib.ts':library,'tsconfig.json':config}
    before=predict(cache,ver,inputs)
    assert candidates_for(*before)==(set(),{'vendor-types'})
    inputs['node_modules/vendor-types/index.d.ts']='export interface Fault { reason: string }'
    after=predict(cache,ver,inputs)
    result=[]
    for j,tag in enumerate(['second','generic','unknown','local','import_type','shadow','alias','property']):
        k=('main.ts',j)
        a,b=before[1][k]
        u,v=after[1][k]
        expected=tag in ('second','import_type')
        tracked=any('vendor-types' in c['imports'] for c in a['calls'])
        assert tracked==expected,(tag,a['calls'])
        assert (codes(a)!=codes(b))==(tag in ('property','local'))
        assert (codes(u)!=codes(v))==(tag in ('property','local','second','import_type','alias'))
        result.append(dict(ts=ver,example=tag,tracked=int(tracked),without=codes(a),with_types=codes(u),
                           R=int(codes(a)!=codes(b)),P=int(codes(u)!=codes(v))))
    return result

def controls(cache,out):
    versions=sorted({'4.4.3'}|{r['new_ts'] for r in projects(out)})
    with ThreadPoolExecutor(max_workers=2) as pool:
        data=list(pool.map(lambda ver:mechanisms(cache,ver),versions))
    write(out/'controls.csv',[x for group in data for x in group])

def development(cache,out):
    r=next(x for x in projects(V10) if x['id']=='P348')
    source=cache.parent/'v10'
    if not (source/'window/P348.git/HEAD').exists():source=cache/'development'
    d=bare(source,r['id'],'window')
    if missing(d,[r['parent']]):fetch(d,r['repo'],'--depth=1',r['parent']+':refs/study/dev')
    m=tree(d,r['parent'])
    ensure(d,r['repo'],[m['yarn.lock']])
    counts,forecast,details,calls,packages=root(cache,r,source)
    assert counts['D']==0 and counts['P']==1 and counts['new_dts']==35
    assert [x['line'] for x in forecast if x['P']]==[37]
    write(out/'development.csv',forecast)

if __name__=='__main__':
    cache=Path(sys.argv[1])
    if 'pilot' in sys.argv:
        print(mechanisms(cache,'4.4.3'))
        development(cache,V11)
    else:controls(cache,V11)
