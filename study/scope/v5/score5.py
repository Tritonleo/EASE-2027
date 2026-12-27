"""Pair archived file contents with static formatter outputs and later first-parent events."""
from follow import HERE,rows,write,ensure,read,tree,path,parallel,snapshots,stamp,digest
from intervention import comma_only
from collections import Counter
from pathlib import Path
import hashlib,sys,json

def repeated(cache,key):
    a,b=[(cache/f'{key}-{i}.json').read_bytes() for i in (1,2)]
    assert a==b,key
    return json.loads(a)

def strict(r):
    return int(r['group']=='both_unset' and not r['error'] and not r['extra_error'] and
              r['source']==r['old']==r['old_es5']==r['pin']!=r['drop']==r['old_all']==r['new_all']==r['actual']
              and int(r['only_commas']))

def results(cache,root):
    records=[r for r in rows(root/'inputs.csv') if r['status']=='used']
    groups={r['id']:r['group'] for r in rows(root/'cohort.csv')}
    table=[]
    for obs,primary,extra in zip(records,repeated(cache,'format'),repeated(cache,'extra'),strict=True):
        for key in ('id','path'):assert primary[key]==extra[key]==obs[key]
        assert primary['source']==obs['old_oid']
        t=dict(**{**primary,**extra},group=groups[obs['id']],merged=obs['merged_oid'])
        table.append(dict(**t,strict=strict(t)))
    return table

def summarize(table):
    data=[]
    for k in sorted({r['id'] for r in table}):
        items=[r for r in table if r['id']==k]
        ok=[r for r in items if not r['error']]
        cli=[r for r in ok if r['cli_old']!='' and r['cli_new']!='']
        assert all(x['group']=='both_unset' for x in cli)
        data.append(dict(id=k,group=items[0]['group'],n=len(items),scored=len(ok),
          changed=sum(r['merged']!=r['source'] for r in items),
          old_matches=sum(r['old']==r['source'] for r in ok),
          pin_matches=sum(r['pin']==r['merged'] for r in ok),
          drop_matches=sum(r['drop']==r['merged'] for r in ok),
          config_matches=sum(r['actual']==r['merged'] for r in ok),
          changed_matches=sum(r['actual']==r['merged']!=r['source'] for r in ok),
          differ=sum(r['pin']!=r['drop'] for r in ok),
          only_insertions=sum(int(r['only_commas']) for r in ok),
          strict=sum(int(r['strict']) for r in ok),cli_files=len(cli),
          cli_disagreements=sum(int(r[c])!=(r['source']!=r[a]) for r in cli
                                   for c,a in [('cli_old','old'),('cli_new','actual')])))
    return data

def windows(root,table):
    options={r['id']:r['new_options'] for r in rows(root/'cohort.csv')}
    observed=rows(root/'window-files.csv')
    data=[]
    for w in rows(root/'windows.csv'):
        k=w['id']
        if not w['options']:continue
        # Same config at all observed endpoints. If this changes, recompute rather than carry it over.
        assert options[k]==w['options']
        m={r['path']:r['oid'] for r in observed if (r['id'],r['arm'],r['days'])==(k,w['arm'],w['days'])}
        items=[r for r in table if r['id']==k and not r['error']]
        data.append(dict(arm=w['arm'],id=k,days=w['days'],status=w['state'],n=len(items),
                     present=sum(bool(m[r['path']]) for r in items),
                     **{a:sum(m[r['path']]==r[a] for r in items) for a in ['source','pin','drop','actual']},
                     strict_follow=sum(int(r['strict']) and m[r['path']]==r['drop'] for r in items)))
    return data

def load_history(root,k):
    return [r for r in rows(root/'sequence.csv') if r['id']==k]

def exposures(cache,root,r,table):
    k=r['id'];d=path(cache,k)
    seq=load_history(root,k)
    track={x['path']:x for x in table if x['id']==k and int(x['strict'])}
    found=next(t['found']=='1' for t in rows(root/'branches.csv') if t['id']==k)
    censor=next((x for x in rows(root/'events.csv') if x['arm']=='primary' and x['id']==k and x['stop']),None)
    if censor:seq=seq[:int(censor['step'])-1]
    chain=[r['sha']]+[x['commit'] for x in seq]
    times=[r['merged']]+[x['available'] for x in seq]
    assert found or not seq
    first={}
    for j,(m,src) in enumerate(snapshots(d,chain,track)):
        for n,x in track.items():
            if n not in first and src[n]!=x['source']:
                first[n]=(j,src[n])
    out=[]
    for n,x in track.items():
        j,h=first.get(n,(None,''))
        if j is None:status='branch_unavailable' if not found else 'censored' if censor else 'no_edit'
        elif not h:status='missing'
        elif h!=x['drop']:status='other_edit'
        else:status='at_merge' if not j else 'later'
        out.append(dict(id=k,path=n,status=status,step='' if j is None else j,
           commit=chain[j] if j is not None else '',oid=h,
           seconds=stamp(times[j])-stamp(times[0]) if j is not None else '',
           end=censor['stop'] if censor else ('window' if found else 'branch_unavailable')))
    return out

def edits(cache,root,anchor,table,later=False):
    k=anchor['id'];d=path(cache,k)
    records=[r for r in table if r['id']==k]
    if later:
        seq=load_history(root,k)
        a,b=seq[0]['commit'],seq[1]['commit']
        left,right=tree(d,a),tree(d,b)
    else:
        a=next(x['parent'] for x in rows(root/'parents.csv') if x['id']==k)
        b=anchor['sha']
        left={r['path']:r['source'] for r in records}
        right={r['path']:r['merged'] for r in records}
    changed=[r for r in records if left.get(r['path'])!=right.get(r['path'])]
    oids={m[r['path']] for r in changed for m in [left,right]}
    ensure(d,anchor['repo'],oids)
    raw=read(d,oids)
    out=[]
    for r in changed:
        n=r['path'];x=left[n];y=right[n]
        before,after=raw[x],raw[y]
        assert x==r['source']
        simple=comma_only(before.decode(),after.decode())
        out.append(dict(id=k,path=n,stage='later' if later else 'merge',before=a,after=b,
                     original=x,merged=y,after_sha256=digest(after),comma_only=int(simple),
                     count=len(after)-len(before) if simple else '',matches=int(r['actual']==y),
                     strict=int(r['strict']),all_drift=int(r['old_all']!=r['new_all'])))
    return out

def matched(root,table):
    # Post-hoc common denominators. No imputation from another window or an unknown branch.
    data=[]
    files=rows(root/'window-files.csv')
    for w in rows(root/'windows.csv'):
        if not w['options']:continue
        items=[r for r in table if r['id']==w['id'] and int(r['strict'])]
        if not items:continue
        m={x['path']:x['oid'] for x in files if (x['arm'],x['id'],x['days'])==(w['arm'],w['id'],w['days'])}
        data.append(dict(arm=w['arm'],days=w['days'],id=w['id'],n=len(items),
             merge_pin=sum(r['pin']==r['merged'] for r in items),
             merge_drop=sum(r['drop']==r['merged'] for r in items),
             end_pin=sum(r['pin']==m[r['path']] for r in items),
             end_drop=sum(r['drop']==m[r['path']] for r in items),
             end_neither=sum(m[r['path']] not in (r['pin'],r['drop']) for r in items)))
    return data

def main(cache,out,root=HERE):
    table=results(cache,root)
    write(out/'files.csv',table)
    summary=summarize(table)
    write(out/'summary.csv',summary)
    write(out/'window-scores.csv',windows(root,table))
    write(out/'matched.csv',matched(root,table))
    anchors=rows(root/'anchors.csv')
    jobs=[r for r in anchors if any(x['id']==r['id'] and x['strict'] for x in table)]
    done=parallel(jobs,lambda r:exposures(cache,root,r,table))
    assert len(done)==len(jobs)
    reached=[r for batch in done for r in batch]
    write(out/'first-edit.csv',reached)
    edited=[]
    for r in anchors:
        if any(x['id']==r['id'] and x['changed'] for x in summary):edited.extend(edits(cache,root,r,table))
        if r['id']=='M11-01':edited.extend(edits(cache,root,r,table,True))
    write(out/'edits.csv',edited)
    print('first edits',Counter((x['id'],x['status']) for x in reached))
    print('edits',Counter((x['id'],x['comma_only'],x['matches'],x['all_drift']) for x in edited))
    print('insertions',sum(x['count'] or 0 for x in edited))

if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
