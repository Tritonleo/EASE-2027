"""Compare in-memory JS and diagnostic hashes for P250. Never load the emitted JS."""
from factorial9 import variants,compile9,flatten,metrics,rows,ROOT,write,Path,sys,defaultdict,ThreadPoolExecutor
import hashlib,json

def summary(data):
    return hashlib.sha256(json.dumps(sorted(data),separators=(',',':')).encode()).hexdigest()

def compare(cache,out):
    generate=variants(cache)
    original=generate([False]*5)
    def run(files,arm='D',bindings=()):
        ins=defaultdict(list)
        for x in bindings:ins[x['path']].append(x['end'])
        obj=compile9(cache,'4.4.2',files,arm,ins,mode='emitHashes')
        assert not metrics(obj)['syntax']
        return obj
    base=run(original)
    bare=[x for x in flatten(base) if x['kind']=='bare']
    anchors=[(r['path'],int(r['line'])) for r in rows(ROOT/'annotations.csv')]
    anchors.append(('src/utils/db.ts',182))
    chosen=[]
    for key in anchors:
        x,=[x for x in bare if (x['path'],x['line'])==key]
        chosen.append(x)
    assert len(bare)==23 and 2345 in chosen[-1]['codes']
    cases=[('base','D',[]),('global','G',[]),('all_local','L',bare),('four_local','L',chosen)]
    for tag,x in zip('ABCF',chosen,strict=True):
        cases.append(('omit_'+tag,'L',[y for y in chosen if y!=x]))
    cases.extend([('ABCE','D',[]),('ABCDE','D',[])])
    def measure(case):
        tag,arm,bindings=case
        inputs=generate([c in tag for c in 'ABCDE']) if tag in ('ABCE','ABCDE') else original
        obj=base if tag=='base' else run(inputs,arm,bindings)
        assert set(base['outputs'])==set(obj['outputs'])
        diff=[n for n,h in sorted(obj['outputs'].items()) if base['outputs'][n]!=h]
        msgs=[(n,code,h) for n,f in obj['files'].items() for code,h in f['messages']]
        assert len(msgs)==sum(f['all'] for f in obj['files'].values())
        items=list(flatten(obj))
        codes=sorted(code for x in items for code in x['codes'])
        row=dict(variant=tag,any=sum(x['type']=='any' for x in items),unknown=sum(x['type']=='unknown' for x in items),
            ts2571=codes.count(2571),ts2345=codes.count(2345),ts2339=codes.count(2339),
            semantic=len(msgs),unresolved=metrics(obj)['unresolved'],diagnostics_sha256=summary(msgs),
            js_files=len(obj['outputs']),js_sha256=summary(obj['outputs'].items()),changed=len(diff),paths='|'.join(diff))
        print(tag,row['any'],row['semantic'],row['changed'],flush=True)
        return row,obj['outputs']
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(measure,cases))
    write(out/'emit.csv',[row for row,m in results])
    write(out/'javascript.csv',[dict(path=n,**{row['variant']:m[n] for row,m in results}) for n in sorted(base['outputs'])])

if __name__=='__main__':
    compare(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else ROOT)
