"""Recover a recorded merge without jumping to another branch. Reuse frozen V8 tips."""
from old9 import *

def rescue(cache,r):
    k=r['id'];d=bare(cache,k,'window')
    if not (d/'refs/study/window').exists():
        fetch(d,r['repo'],'--shallow-since=2021-06-01T00:00:00Z',r['tip']+':refs/study/window')
    seq=times(d)
    assert seq[-1][1]==r['tip']
    report=dict(id=k,repo=r['repo'],old_sha=r['base'],tip=r['tip'],merge='',utc='',version='',strict='',status='')
    if missing(d,[r['base']]):return dict(report,status='missing')
    descendants=set(git(d,'rev-list','--ancestry-path',r['base']+'..'+r['tip']).decode().split())
    pos=next((i for i,(_,h) in enumerate(seq) if h in descendants),None)
    if not pos:return dict(report,status='unconfirmed')
    when,h=seq[pos]
    header=git(d,'cat-file','commit',h).split(b'\n\n',1)[0]
    parents=[x.decode() for x in re.findall(rb'^parent ([0-9a-f]{40})$',header,re.M)]
    assert len(parents)>=2 and parents[0]==seq[pos-1][1] and parents[0] not in descendants
    m=metadata(tree(d,h))
    ensure(d,r['repo'],m.values());blobs=read(d,m.values())
    ver,state=evaluate(m,blobs)
    parsed=parse(cache,{v:blobs[v] for n,v in m.items() if isconfig(n)})
    local,strict,value,_=config_state('tsconfig.json',m,parsed)
    state='ok' if ver in VERSIONS and strict=='true' and value=='unset' and when<BEGIN else 'ineligible'
    return dict(report,merge=h,utc=utc(when),version=ver,strict=strict,status=state)

def history(cache,out,legacy=False):
    prefix='recovered-' if legacy else ''
    if legacy:
        work=[r for p in ('','extra-') for r in rows(V8/(p+'history.csv')) if r['status']=='off_first_parent']
        merged=parallel(work,lambda r:rescue(cache,r),3)
        assert len(merged)==len(work)
        write(out/'merges.csv',merged)
        work=[dict(r,sha=r['merge'],group='recovered') for r in merged if r['status']=='ok']
    else:
        work=[r for r in rows(ROOT/'baseline.csv') if r['group'] in ('read','unused','none')]
    filename=ROOT/(prefix+'history.csv')
    pins={r['id']:r['tip'] for r in rows(filename)} if filename.exists() else {}
    def follow(r):
        fixed=r.get('tip') or pins.get(r['id'])
        return trace(cache,r,fixed,anchor_ts=r['version'],since='2021-06-01' if legacy else '2021-05-01')
    table=parallel(work,follow,3)
    if table:
        write(out/(prefix+'history.csv'),[x for x,y in table])
        dump(out,prefix+'versions',[z for x,y in table for z in y],['id','sha','ts'])
    print(Counter(x['status'] for x,y in table))
    assert len(table)==len(work)

if __name__=='__main__':
    history(Path(sys.argv[1]),ROOT,'legacy' in sys.argv[2:])
