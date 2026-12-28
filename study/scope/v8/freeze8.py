"""Auditable decisions on concurrent edits. Independent of compiler outcomes."""
from admit8 import *

def freeze(out,prefix=''):
    items=rows(HERE/(prefix+'admit.csv'))
    decisions=rows(HERE/(prefix+'review.csv'))
    manual={(x['id'],x['index'],x['path'],x['line']):x['decision'] for x in decisions}
    result=[]
    for x in items:
        status=x['status']
        if status=='review':
            status=manual.pop((x['id'],x['index'],x['path'],x['line']))
            assert status in ('include','rewrite','move','uncertain')
        if status=='include':result.append(x)
    assert not manual
    result.sort(key=lambda x:(x['id'],int(x['index']),x['path'],int(x['order'])))
    dump(out,prefix+'frozen',result,list(items[0]) if items else ['id','index','sha','path','order'])

if __name__=='__main__':
    freeze(HERE,sys.argv[1] if len(sys.argv)>1 else '')
