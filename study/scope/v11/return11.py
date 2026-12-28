"""After inspecting the misses: change only the declared result of three write methods."""
from predict11 import *
from itertools import product

def output_types(cache,out):
    r=next(r for r in projects(out) if r['id']=='P558')
    _,_,base=old_input(cache,r)
    lib=next(x for x in rows(out/'node-roots.csv') if x['id']=='P558')
    deps=types(cache,'@types/node',lib['version'],lib['integrity'])
    sites=[x for x in rows(out/'forecast.csv') if x['id']=='P558' and x['path'].startswith('src/parsers/') and x['usage']=='other']
    assert len(sites)==6 and len({x['signature'] for x in sites})==1
    def run(pair):
        ambient,t=pair
        files=base.copy()
        for n in sorted({x['path'] for x in sites}):
            files[n],count=re.subn(r'(public async write\([^\n]+\): Promise\s*<)Buffer( \| Error>)',
                                  lambda m:m[1]+t+m[2],base[n])
            assert count==1
        if ambient:files.update(deps)
        _,found=predict(cache,r['new_ts'],files,['node'] if ambient else None)
        result=[]
        for x in sites:
            n=x['path']
            a,b=found[n,int(x['order'])]
            assert a['signature']==x['signature']==b['signature']
            method=re.findall(r'public async (read|write)\(', '\n'.join(files[n].splitlines()[:int(x['line'])]))[-1]
            result.append(dict(id=r['id'],path=n,line=x['line'],method=method,ambient=ambient,result_type=t,
                    strict=codes(a),global_codes=codes(b),selected=int(codes(a)!=codes(b))))
        return result
    with ThreadPoolExecutor(max_workers=2) as pool:
        result=list(pool.map(run,product((0,1),('Buffer','unknown','Uint8Array'))))
    write(out/'return-types.csv',[r for group in result for r in group])

if __name__=='__main__':output_types(Path(sys.argv[1]),V11)
