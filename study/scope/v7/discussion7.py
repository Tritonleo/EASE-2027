"""Keep raw PR text local. Record time, provenance and digest for each item."""
from sample7 import *

def documents(cache,r):
    k=r['id']
    x=json.loads((cache/(k+'.json')).read_bytes())
    yield 'description',x,x['title']+'\n'+(x.get('body') or '')
    for field,endpoint in [('issue','issues'),('inline','pulls')]:
        n=int(r[field])
        if n:
            address=url(r).replace('/pulls/','/'+endpoint+'/')+'/comments?per_page=100'
            comments=json.loads(get(address,cache/(k+'-'+field+'.json')))
            assert n==len(comments)
            for c in comments:
                yield field,c,c.get('body') or ''

def evidence(cache,out):
    result=[]
    for r in jobs():
        for i,(kind,x,body) in enumerate(documents(cache,r)):
            valid=x['created_at']<=r['merged'] and x['updated_at']<=r['merged']
            result.append(dict(id=r['id'],item=r['id']+'-'+str(i),kind=kind,
                author_type=(x['user'] or {}).get('type','missing'),created=x['created_at'],
                updated=x['updated_at'],asof=int(valid),link=x['html_url'],sha256=digest(body.encode())))
    write(out/'evidence.csv',result)
    print('documents',len(result))

if __name__=='__main__':
    evidence(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else HERE)
