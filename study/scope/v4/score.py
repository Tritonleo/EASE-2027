"""Per-site attribution, strict and sensitivity arms. Only archived hashes and bits are read."""
from collections import Counter
import json,sys
from pathlib import Path
from sample import HERE,rows,write
from lock import read_same,issue,select

def vote(old,prior,new,candidate):
    demands={x for x in (prior,new) if x!=old} or {old}
    return 'review' if len(demands)>1 else 'pass' if candidate in demands else 'reject'

def analyze(folder):
    get=lambda f:json.loads((folder/(f+'.json')).read_bytes())
    clients={r['id']:r for r in rows(folder/'clients.csv') if r['main']=='1'}
    inputs=rows(folder/'inputs.csv')
    picks=rows(folder/'picks.csv')
    assert rows_equal(select(inputs,get('old')),picks)
    source=get('merged')
    metrics=[];sites=[];arms=[];outcomes=[]
    for r in rows(folder/'paths.csv'):
        k=r['key']
        old=get('old')[k]['source']
        current=source.get(k,{}).get('source')
        reason=issue([old,current]) if current else r['state']
        if current and 'hash' in current: assert current['hash']==r['merged_sha256']
        changes=sum(old['sites'][t]!=current['sites'][t] for t in old['sites']) if not reason else ''
        outcomes.append(dict(id=r['id'],key=k,state=r['state'],omitted=reason,actual_field_edits=changes))
    for suffix,condition in [('','primary'),('-off','noembed')]:
        before,after=get('old'+suffix),get('new'+suffix)
        assert set(before)==set(after)=={x['key'] for x in inputs}
        records={}
        for inp in inputs:
            pid,k=inp['id'],inp['key']
            if pid not in clients: continue
            mode=clients[pid]['before']
            assert clients[pid]['options_equal']=='1'
            x,y=before[k],after[k]
            assert x['source']==y['source']
            assert x['source']['hash']==inp['source_sha256']
            reason=issue([*x.values(),*y.values()])
            meta=dict(condition=condition,id=pid,key=k,kind=inp['kind'],mode=mode)
            local=[]
            if not reason:
                for t in x['unset']['sites']:
                    def val(d,h):return d[h]['sites'][t]
                    o,p,u,c=val(x,'unset'),val(x,mode),val(y,'unset'),val(y,mode)
                    oe,oa,ue,ua=val(x,'es5'),val(x,'all'),val(y,'es5'),val(y,'all')
                    attributed=o!=u and o==oe and u==ua and oe==ue and oa==ua
                    item=dict(**meta,site=t,original=val(x,'source'),O=o,P=p,U=u,C=c,
                           es5_old=oe,es5_new=ue,all_old=oa,all_new=ua,
                           default_shift=int(attributed),actual_simulated_shift=int(c!=p),
                           protected=int(attributed and o==p and c==p and mode=='es5'),
                           stable_es5=int(oe==ue),stable_all=int(oa==ua),
                           B3_keep=vote(o,p,u,c),B3_drop=vote(o,p,u,u),
                           B4_keep='pass' if mode!='unset' else 'inherit',
                           B4_drop=('inherit' if mode=='unset' else 'pass' if c==u else 'reject'))
                    local.append(item)
            sites+=local
            def count(name):return sum(r[name] for r in local) if not reason else ''
            obs=dict(**meta,omit=reason,sites=len(local) if not reason else '',
                   raw=int(x['unset'].get('hash')!=y['unset'].get('hash')),
                   full_profile_change=int(x[mode].get('hash')!=y[mode].get('hash')),
                   changed=sum(r['O']!=r['U'] for r in local) if not reason else '',
                   default_shift=count('default_shift'),simulated=count('actual_simulated_shift'),
                   protected=count('protected'),es5_drift=sum(1-r['stable_es5'] for r in local) if not reason else '',
                   all_drift=sum(1-r['stable_all'] for r in local) if not reason else '')
            metrics.append(obs)
            records[k]=obs
        for pid in sorted(clients):
            allkeys=[r['key'] for r in inputs if r['id']==pid and r['kind']=='client']
            if not allkeys:continue
            sets={a:[r['key'] for r in picks if r['id']==pid and r['arm']==a] for a in ['S','T','F']}
            assert all(len(g)==len(set(g))==min(3,len(allkeys)) for g in sets.values())
            for arm,keys in {**sets,'full':allkeys}.items():
                hits=[i for i,k in enumerate(keys,1) if records[k]['default_shift']]
                arms.append(dict(condition=condition,id=pid,arm=arm,n=len(keys),
                   scored=sum(not records[k]['omit'] for k in keys),
                   reachable=sum(bool(records[k]['sites']) for k in keys),hits=len(hits),
                   first_hit=(hits[0] if hits and arm!='full' else ''),
                   overlap_ST=len(set(sets['S'])&set(sets['T'])),overlap_SF=len(set(sets['S'])&set(sets['F'])),
                   overlap_TF=len(set(sets['T'])&set(sets['F'])),
                   old_run_cost={'S':len(keys),'T':len(allkeys),'F':2*len(allkeys),
                                 'full':len(allkeys)}[arm],new_run_cost=len(keys)))
    return {'files.csv':metrics,'sites.csv':sites,'budget.csv':arms,'actual.csv':outcomes}

def rows_equal(a,b):
    return [{k:str(v) for k,v in r.items()} for r in a]==b

def main(cache,folder):
    for stem in ('new','new-off','merged'): read_same(cache,stem,folder)
    data=analyze(folder)
    for f,items in data.items():write(folder/f,items)
    for condition in ('primary','noembed'):
        files=[r for r in data['files.csv'] if r['condition']==condition and r['kind']=='client']
        print(condition,'omitted',Counter(r['omit'] for r in files))
        print('files',[(r['key'],r['default_shift'],r['simulated'],r['protected']) for r in files if r['default_shift']])
        ss=[r for r in data['sites.csv'] if r['condition']==condition and r['kind']=='client']
        print('sites',len(ss),'raw',sum(x['raw'] for x in files if not x['omit']),'config',sum(x['full_profile_change'] for x in files if not x['omit']))
        print(Counter((x['id'],x['site'].split('-')[0],x['original'],x['O'],x['P'],x['U'],x['C'])
                  for x in ss if x['default_shift']))
        for a in ('S','T','F','full'):
            t=[r for r in data['budget.csv'] if r['condition']==condition and r['arm']==a]
            print(a,*[sum(x[k] for x in t) for k in ('n','scored','reachable','hits','old_run_cost','new_run_cost')])

if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
