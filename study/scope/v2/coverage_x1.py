"""Exploratory finite-population calculation. No inference beyond this fixed corpus."""
from math import comb
from pathlib import Path
import sys
from assets import HERE,rows,write_csv

def detect(n,k,m):
    if not 0<=m<=n or not 0<=k<=n:
        raise ValueError((n,k,m))
    return 1-comb(n-k,m)/comb(n,m)

def build(folder):
    all_ids={r['sha256'] for r in rows(folder/'corpus.csv') if r['status']=='include'}
    failures={r['sha256'] for r in rows(folder/'losses.csv') if r['version']=='1.32.0'}
    changed={r['sha256'] for r in rows(folder/'fine-changes.csv')}
    assert changed<=all_ids-failures
    result=[]
    for event,ids,hits in [('initial_loss',all_ids,failures),('new_text',all_ids,changed),
                           ('new_text_after_acceptance',all_ids-failures,changed)]:
        n,k=len(ids),len(hits)
        for m in [1,5,10,25,50,100,200,n]:
            result.append(dict(event=event,population=n,hits=k,budget=m,
                        probability=f'{detect(n,k,m):.8f}',
                        minimum_for_50pct=next(i for i in range(n+1) if detect(n,k,i)>=.5),
                        minimum_for_90pct=next(i for i in range(n+1) if detect(n,k,i)>=.9)))
    return result

if __name__=='__main__':
    folder=Path(sys.argv[1]) if len(sys.argv)>1 else HERE/'x1'
    write_csv(folder/'sampling.csv',build(folder))
