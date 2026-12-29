"""Conditional secondary sample. Select without consulting post-anchor data."""
from history14 import *
from pre14 import pre14
from follow14 import follow14

def select(rows):
    if sum(x['state']=='candidate' for x in rows)>=4:return []
    return [x for x in rows if x['state']=='no_cast' and int(x['bare'])>0]

def sample(cache,out):
    data=select(rows(out.parent/'baseline.csv'))
    dump(out,'baseline',data,['id','state','bare'])
    print('late',len(data))

def trace_late(cache,out):history14(cache,out,late=True)
def parent_late(cache,out):parent14(cache,out,late=True)

if __name__=='__main__':
    out=V14/'late'
    out.mkdir(exist_ok=True)
    for stage in sys.argv[2:]:
        {'sample':sample,'history':trace_late,'parent':parent_late,'pre':pre14,'follow':follow14}[stage](Path(sys.argv[1]),out)
