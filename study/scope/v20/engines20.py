"""Fetch two portable, pinned CLI runtimes. No installation or PATH changes."""
from frame20 import *
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZipFile
from io import BytesIO

ENGINES={
'deno':('https://github.com/denoland/deno/releases/download/v2.2.12/deno-x86_64-pc-windows-msvc.zip',
        '74dfa60a258f5a06ab339c6b4a33446c98d48f551201657fa5c8f28bb48b86b3'),
'node18':('https://nodejs.org/dist/v18.20.8/win-x64/node.exe',
          '3bc28aab59b609a6f359f456641789d646081291fc6505d6df2335e6eac89ae3')}
def stage(root,k):
    url,want=ENGINES[k]
    buf=get(url,root/'engines'/(k+'.archive'),limit=140*1024*1024)
    assert digest(buf)==want
    if k=='deno':
        with ZipFile(BytesIO(buf)) as archive:buf=archive.read('deno.exe')
    out=root/'engines'/(k+'.exe')
    if out.exists():assert out.read_bytes()==buf
    else:out.write_bytes(buf)
    return dict(engine=k,url=url,download=want,binary=digest(buf))
if __name__=='__main__':
    with ThreadPoolExecutor(2) as pool:
        result=list(pool.map(lambda k:stage(Path(sys.argv[1]),k),ENGINES))
    write(D/'engines.csv',result)
    print([r['engine'] for r in result])
