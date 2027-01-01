"""Fetch two immutable npm tarballs. No package manager or install script."""
import base64,hashlib,io,json,re,sys,tarfile,urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import sha,put,write_csv
ORIGIN='https://registry.npmjs.org/groq-js'
VERSIONS={'1.0.0':'9bb981fce34f70c51fce96f2d418cd4da5090333','1.0.1':'32c5c6bd1b2780357f3f7d027082f38af97e7238'}
def fetch(file,url,limit):
    if file.exists():return file.read_bytes()
    with urllib.request.urlopen(url,timeout=25) as resp:
        assert resp.geturl()==url
        data=resp.read(limit+1)
    assert len(data)<=limit
    put(file,data)
    return data
def main(w):
    m=json.loads(fetch(w/'registry.json',ORIGIN,5000000))
    manifest=[]
    for version,rev in VERSIONS.items():
        info=m['versions'][version]
        dist=info['dist']
        url=ORIGIN+'/-/groq-js-'+version+'.tgz'
        assert info['gitHead']==rev and dist['tarball']==url
        data=fetch(w/(version+'.tgz'),url,1200000)
        digest='sha512-'+base64.b64encode(hashlib.sha512(data).digest()).decode()
        assert digest==dist['integrity']
        with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as tar:
            assert sum(f.size for f in tar)==dist['unpackedSize']<800000
            seen=set()
            for f in tar:
                if not f.isfile():continue
                name=f.name.removeprefix('package/')
                if not re.fullmatch(r'(src/[\w./-]+\.(ts|js)|dist/1\.(esm|umd)\.(mjs|cjs|d\.ts)|package\.json|README\.md)',name):continue
                assert name not in seen and '..' not in name
                seen.add(name)
                x=tar.extractfile(f).read()
                put(w/'packages'/version/name,x)
                manifest.append(dict(version=version,commit=rev,published=m['time'][version],
                                 integrity=digest,path=name,sha256=sha(x)))
    write_csv(w/'packages.csv',manifest)
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    main(Path(sys.argv[1]).resolve())
