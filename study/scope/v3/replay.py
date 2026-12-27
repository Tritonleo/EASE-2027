"""Recreate public evidence in a temporary directory using archived package selections."""
import sys
import tempfile
from pathlib import Path
import argparse
from distfiles import HERE,rows,write_csv,package
from inputs import collect
import origin
import choose
import measure
import score
import sensitivity
import counterfactual
import input_only
import review

def rebuild(cache,folder,reuse):
    cache.mkdir(exist_ok=True,parents=True)
    versions=rows(HERE/'black.csv')
    for f in ['black-start.csv','black-origin.csv','black.csv','ruff.csv']:
        (folder/f).write_bytes((HERE/f).read_bytes())
    for r in versions: package(cache,r)
    origin.main(cache,folder)
    data,pool,inventory=collect(cache)
    write_csv(folder/'pool.csv',pool)
    write_csv(folder/'inventory.csv',inventory)
    choose.prepare(cache,folder)
    for name in ('pool.csv','inventory.csv','edits.csv','picks.csv','origin.json','origin.csv'):
        assert (folder/name).read_bytes()==(HERE/name).read_bytes(),name
    if not reuse:
        for i in (1,2): measure.run(cache,versions,cache/f'b{i}')
    score.main(cache,folder)
    write_csv(folder/'counterfactual.csv',counterfactual.compute(folder))
    write_csv(folder/'sensitivity.csv',sensitivity.simulate(folder))
    input_only.run(cache,folder,folder)
    results=list(folder.glob('*.csv'))
    assert set(f.name for f in results)==set(f.name for f in HERE.glob('*.csv'))-{
        'queries.csv','frame.csv','coding.csv'}
    for f in results:
        assert f.read_bytes()==(HERE/f.name).read_bytes(),f.name
    print(len(results)-4,'rebuilt CSV tables and origin.json matched. Four fixed starting tables used.')

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('cache',type=Path)
    ap.add_argument('--reuse',action='store_true',help='Use existing b1 and b2 Black observation directories')
    args=ap.parse_args()
    if not __debug__: raise RuntimeError('Run without -O')
    with tempfile.TemporaryDirectory() as tmp:
        rebuild(args.cache.resolve(),Path(tmp),args.reuse)
