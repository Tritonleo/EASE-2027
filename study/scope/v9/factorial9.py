"""Exact hunk-level ablation for the identified five edits, not a runtime equivalence test."""
from local9 import *
import difflib,itertools
from concurrent.futures import ThreadPoolExecutor

def minimal(rows0,flag):
    eligible={r['edits'] for r in rows0 if r[flag]}
    return {x for x in eligible if not any(set(y)<set(x) for y in eligible)}

def variants(cache):
    d=bare(cache,'P250','window')
    anchor=rows(ROOT/'annotations.csv')[0]
    before,after=anchor['before_sha'],anchor['after_sha']
    r=next(x for x in tracks('') if x['id']=='P250')
    base=tree(d,before);final=tree(d,after)
    files,missing=read_files(d,r,base)
    assert not missing
    changes=diffs(d,[before,after])[after]
    assert len(changes)==3 and all(source8(n) for n in changes)
    raw=read(d,[final[n] for n in changes])
    edits=[]
    for n in sorted(changes):
        a=files[n].splitlines(keepends=True)
        b=raw[final[n]].decode('utf-8-sig').splitlines(keepends=True)
        for code,i,j,k,l in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
            if code!='equal':edits.append((n,i,j,b[k:l]))
    # One db.ts rewrite can be broken into adjacent pieces by a line matcher. Keep it as a single region.
    db='src/utils/db.ts'
    edits=[e for e in edits if e[0]!=db]
    db_new=raw[final[db]].decode('utf-8-sig').splitlines(keepends=True)
    edits.append((db,172,184,db_new[172:180]))
    assert [i+1 for n,i,j,lines in edits]==[200,357,91,101,173]
    def generate(bits):
        m=files.copy()
        for use,(n,i,j,patch) in reversed(list(zip(bits,edits,strict=True))):
            if not use:continue
            src=m[n].splitlines(keepends=True)
            m[n]=''.join(src[:i]+patch+src[j:])
        return m
    complete=generate([True]*5)
    assert all(complete[n].encode()==raw[final[n]] for n in changes)
    return generate

def subsets(cache,out):
    generate=variants(cache)
    def run(bits):
        obj=compile9(cache,'4.4.2',generate(bits),'D')
        items=list(flatten(obj))
        codes=sorted(code for x in items for code in x['codes'])
        label=''.join(c for c,bit in zip('ABCDE',bits) if bit)
        assert not metrics(obj)['syntax']
        print(label or 'base',flush=True)
        return dict(edits=label,count=sum(bits),any=sum(x['kind']=='any' for x in items),
            bare=sum(x['kind']=='bare' for x in items),bound=sum(bool(x['type']) for x in items),
            ts2571=codes.count(2571),ts2345=codes.count(2345),catch_codes='|'.join(map(str,codes)),
            all_semantic=sum(f['all'] for f in obj['files'].values()),unresolved=metrics(obj)['unresolved'],
            targets_clear=int(not set(codes)&{2571,2345}))
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(run,itertools.product((0,1),repeat=5)))
    assert results[0]['edits']=='' and results[-1]['edits']=='ABCDE'
    for x in results:
        x['matches_real']=int(x['catch_codes']==results[-1]['catch_codes'])
    for flag in ('targets_clear','matches_real'):
        reduced=minimal(results,flag)
        for x in results:x['minimal_'+flag]=int(x['edits'] in reduced)
        print(flag,sorted(reduced))
    write(out/'subsets.csv',results)

if __name__=='__main__':
    subsets(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else ROOT)
