"""Post-hoc adaptation of Hu et al. (FSE 2025), Definition 6. Not a replication."""
from paired13 import *

def count_rule(before,after):
    if before['status']!='ok' or after['status']!='ok':
        return dict(old_count='',new_count='',increased='',by_code='',agree='')
    left,right=[sum(counts(x['extra']).values()) for x in (before,after)]
    increased=int(right>left)
    typed=classify(before,after)['new']
    return dict(old_count=left,new_count=right,increased=increased,by_code=typed,agree=int(typed==increased))

def compare13(cache,out):
    result=[]
    for name,group in [('measurements','env'),('sensitivity-checks','method')]:
        points=defaultdict(list)
        for row in rows(out/(name+'.csv')):
            points[row['site'],row['step'],row[group]].append(row)
        for (site,step,mode),pair in points.items():
            before,after=pair
            assert before['side']=='old' and after['side']=='new'
            result.append(dict(site=site,step=step,mode=mode,id=before['id'],year=before['year'],
                binding=before['binding'],after30=before['after30'],**count_rule(before,after)))
    write(out/'count-rule.csv',result)

if __name__=='__main__':compare13(Path(sys.argv[1]),V13)
