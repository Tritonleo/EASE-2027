"""Read four specific upstream files as inert text and extract their assertions."""
import ast,hashlib,json,re
from pathlib import Path
FILES={
 'test/parse.test.ts':'728072c323f4be7dfac1ecbe797a9716bd3c03d1',
 'test/evaluate.test.ts':'3c7f72136d3e64cfee92eed8c38a64b2959613ec',
 'test/functions.test.ts':'d12186b77f5b2038a1d34b7801a5c6ca91496643',
 'tap-snapshots/test/parse.test.ts.test.cjs':'8f46c084f247960418e0ed2b3323f0812fd05784'}
def extract(w):
    from build import sha,blob
    raw={}
    manifest=[]
    for path,oid in FILES.items():
        data=(w/'blobs'/oid).read_bytes()
        assert blob(data)==oid
        raw[path]=data.decode()
        manifest.append(dict(path=path,blob=oid,sha256=sha(data)))
    parse,ev,func,snap=raw.values()
    fixtures=[]
    def add(src,num,title,q,what,expect=None,**extra):
        group='parse' if src is parse else 'evaluate' if src is ev else 'functions'
        line=src[:src.index("t.test('"+title+"'")].count('\n')+1
        fixtures.append(dict(id=group[0]+str(num).zfill(2),file=group,line=line,title=title,
                       close=int(q=='*[_type == "product"]{name}'),same_type=int('_type ==' in q),
                       query=q,check=what,expect=expect,**extra))
    def literal(x):
        # In the pinned test files these are object keys and JSON-like literals only.
        s=re.sub(r'([{,]\s*)([A-Za-z_]\w*)\s*:',r"\1'\2':",x)
        s=re.sub(r'\b(true|false|null)\b',lambda m:dict(true='True',false='False',null='None')[m[0]],s)
        return ast.literal_eval(s.strip())
    snapshots={}
    for title,obj in re.findall(r'Basic parsing (.*?) > must match snapshot 1.*?\x60\n(.*?)\n\x60',snap,re.S):
        obj=obj.replace('Object {','{').replace('Array [','[')
        snapshots[title]=json.loads(re.sub(r',\s*([}\]])',r'\1',obj))
    assert len(snapshots)==5
    n=0
    for title,q in re.findall(r"  t.test\('([^']+)', async \(t\) => \{\s+const query = \x60([^\x60]+)\x60",parse):
        n+=1
        add(parse,n,title,q,'snapshot',snapshots[title])
    assert n==5
    bad=parse.split("t.test('Query with syntax error'")[1].split('  })')[0]
    expected={k:literal(x) for k,x in re.findall(r't.same\(error.(\w+), (.+?)\)',bad)}
    assert len(expected)==3 and 't.plan(3)' in bad
    add(parse,6,'Query with syntax error',re.search(r'query = \x60(.*?)\x60',bad)[1],'syntax',expected)
    n=6
    for title,check in [('passes with valid selectors','ok'),('fails with invalid selectors','if_equal'),
                        ('fails due to syntax error','if_contains'),('Delta-GROQ','modes')]:
        block=parse.split("t.test('"+title+"'")[1].split('for (const query')[0]
        for q in re.findall(r"^\s+['\x60]([^'\x60]+)['\x60],",block,re.M):
            n+=1
            if check=='modes':
                add(parse,n,title,q,'throw')
                n+=1
                add(parse,n,title,q,'ok',mode='delta')
            else:
                expected={'if_equal':'Invalid selector syntax','if_contains':'Syntax error in GROQ query at position'}.get(check)
                assert not expected or expected in parse
                add(parse,n,title,q,check,expected)
    assert n==30
    parts=re.split(r"^  t.test\('([^']+)', async \(t\) => \{\n",ev,flags=re.M)[1:]
    assert len(parts)==36
    n=0
    for title,block in zip(parts[::2],parts[1::2]):
        if title in ('Delta-GROQ','delta::operation()'):
            q=re.search(r'parse\(\x60([^\x60]+)\x60',block)[1]
            for opts,expected in re.findall(r'evaluate\(tree, (.+)\)\s+t.same\(await value\d.get\(\), (.+)\)',block):
                n+=1
                add(ev,n,title,q,'value',literal(expected),mode='delta',options=literal(opts))
            continue
        q=re.search(r'const query = \x60([^\x60]+)\x60',block)[1]
        if title=='Controlling this':
            for root in literal(re.search(r'const root of (.+)\)',block)[1]):
                n+=1
                add(ev,n,title,q,'value',root,options=dict(root=root))
            continue
        opt={}
        if 'const dataset =' in block:
            if title=='Async documents':
                opt['dataset']=[literal(x) for x in re.findall(r'yield (.+)',block)]
            else:
                opt['dataset']=literal(re.search(r'const dataset = (.*?)\n\s*const (?:tree|query)',block,re.S)[1])
        for name in ['params','identity','sanity']:
            if name+': ' in block:opt[name]=literal(re.search(name+r": (.*)\}\)",block)[1])
        if title=='Override now()':opt['timestamp']=re.search(r"new Date\('([^']+)'\)",block)[1]
        target=literal(re.search(r't.same\(data, (.*?)\)\n  \}\)',block,re.S)[1])
        n+=1
        add(ev,n,title,q,'value',target,options=opt,stream=title=='Async documents')
    assert n==23
    assert 'Date.now() - 5000' in func and 't.same(data.deep.time, data.topTime)' in func
    add(func,1,'returns iso-8601 timestamp','now()','time',options={'dataset':[]})
    add(func,2,'returns the same value for each use in query',re.search(r'const query = \x60([^\x60]+)\x60',func)[1],
        'sameTime',options=dict(dataset=literal(re.search(r'const dataset = (.*?)\n\s*const query',func,re.S)[1])))
    assert len(fixtures)==55
    return manifest,fixtures
