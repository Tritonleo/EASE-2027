"""Inspect the upgrade implementation and follow each retained site after the forecast is frozen."""
from history14 import *
from observed10 import track,DAY

def follow14(cache,out):
    sites=rows(out/'parent-casts.csv')
    work=[r for r in rows(out/'history.csv') if r['id'] in {a['id'] for a in sites}]
    def one(r):
        if int(r['reversals']):
            raise ValueError('non-monotone first parent: review '+r['id'])
        return track(cache,r,sites,days=365)
    data=checked(work,lambda r:guarded(one,r),2)
    dump(out,'windows',[a for a,b,c in data],['id','followup','full'])
    dump(out,'edits',[x for a,b,c in data for x in b],['id','path','order','step'])
    dump(out,'settings',[x for a,b,c in data for x in c],['id','step','local','effective'])
    print('windows, edits',len(data),sum(len(b) for a,b,c in data))

if __name__=='__main__':follow14(Path(sys.argv[1]),V14)
