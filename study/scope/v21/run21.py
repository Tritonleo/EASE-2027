"""Allow only one ephemeral loopback port per CLI process."""
from collect21 import *
import socket
ARMS=['L','A','S1','H']
INPUTS=['default','object','string','success','empty']
def once(root,deno,arm,case,n):
    base=root/'run'
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        local='127.0.0.1:'+str(sock.getsockname()[1])
    env={k:v for k,v in os.environ.items() if k.upper()=='SYSTEMROOT'}
    env.update(DENO_DIR=str(root/'denocache'),DENO_NO_UPDATE_CHECK='1',NO_COLOR='1',NODE_ENV='production')
    args=[str(deno),'run','--no-config','--no-lock','--no-prompt','--cached-only','--node-modules-dir=manual',
          '--allow-read='+str(root.parent),'--allow-net='+local,'--allow-env=NODE_ENV',
          '--location=http://'+local+'/','--import-map='+arm+'.json','state21.mjs',arm,case]
    proc=subprocess.run(args,cwd=base,capture_output=True,env=env,timeout=18)
    if proc.returncode:raise RuntimeError(arm+' '+case+' '+(proc.stdout+proc.stderr).decode('utf8','replace')[:980])
    lines=proc.stdout.decode().splitlines()
    result,=[json.loads(x[4:]) for x in lines if x.startswith('V21 ')]
    assert result['engine']=='2.2.12' and (result['arm'],result['input'])==(arm,case)
    return dict(round=n,**result)
def summarize(data):
    out=[]
    for case in INPUTS:
        for arm in ARMS:
            x,y=[z for z in data if z['input']==case and z['arm']==arm]
            assert dict(x,round=2)==y
            out.append(dict(arm=arm,input=case,action=x['action'],error=x['error'],before='|'.join(x['before']),
                    after='|'.join(x['after']),cleared=int(bool(x['clear'])),loading=int(x['loading'])))
    return out
def run(root,v20):
    deno=v20/'engines/deno.exe'
    expected,=[x['binary'] for x in read(D.parent/'v20/engines.csv') if x['engine']=='deno']
    assert digest(deno.read_bytes())==expected
    (root/'run/state21.mjs').write_bytes((D/'state21.mjs').read_bytes())
    results=[]
    for case in INPUTS:
        for n,arms in enumerate([ARMS,ARMS[::-1]],1):
            for arm in arms:
                r=once(root,deno,arm,case,n)
                if n==1:print(arm,case,r['action'],r['error'],r['after'],flush=True)
                results.append(r)
    out=summarize(results)
    (D/'observations.jsonl').write_bytes(b''.join((json.dumps(x)+'\n').encode() for x in results))
    write(D/'states.csv',out)
if __name__=='__main__':run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
