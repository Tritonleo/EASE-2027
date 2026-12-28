"""Within-window audit. Start with all seven original positions, never choose on a diagnostic."""
from verifyuse8 import *

def ledger(cache,r,targets):
    d,seq=window(cache,r)
    chain=[h for _,h in seq];changes=diffs(d,chain)
    paths={x['path'] for x in targets}
    keys={(ext(n),oid) for delta in changes.values() for n,oids in delta.items() if n in paths for oid in oids if oid}
    index=scan_index(cache,d,r,keys)
    def items(n,oid):return index[oid+ext(n)]['items'] if oid else []
    result=[]
    for t in targets:
        n=t['path'];sig=t['signature'];order=int(t['order'])
        start=int(t['index'])
        for j,(time,h) in enumerate(seq[start+1:],start+1):
            if n not in changes.get(h,{}):continue
            a,b=changes[h][n]
            old,new=items(n,a),items(n,b)
            assert old[order]['signature']==sig
            left=[x['signature'] for x in old]
            right=[x['signature'] for x in new]
            label='';pos=-1
            if not b:label='gone'
            elif left.count(sig)==right.count(sig)==1:label='exact';pos=right.index(sig)
            elif len(left)==len(right) and all(left.count(s)==right.count(s)==1 for s in left if s!=sig) and left.count(sig)==1:
                candidates=[i for i,s in enumerate(right) if s not in left]
                if len(candidates)==1:label='changed';pos=candidates[0]
            if not label:label='uncertain'
            if pos>=0 and new[pos]['kind']!='bare':label='typed_or_removed'
            result.append(dict(id=r['id'],origin=start,path=n,first_line=t['line'],index=j,
                sha=h,days=(time-seq[start][0])//86400,before=a,after=b,old_order=order,new_order=pos,
                old_line=old[order]['line'],line=new[pos]['line'] if pos>=0 else '',
                left=len(old),right=len(new),status=label))
            if label not in ('exact','changed'):break
            sig=right[pos];order=pos
    return result

def study(cache,out):
    result=[]
    for prefix in ('','extra-'):
        frozen=rows(HERE/(prefix+'frozen.csv'))
        for r in rows(HERE/(prefix+'history.csv')):
            later=[x for x in frozen if x['id']==r['id']]
            if later:result+=ledger(cache,r,later)
    write(out/'later.csv',result)
    print(Counter(r['status'] for r in result))

if __name__=='__main__':
    study(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
