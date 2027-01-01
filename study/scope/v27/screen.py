"""Recompute the file screen. Review annotations are manual and explicit."""
import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from collect import V,sha,read,write,frames
REASONS={
'X001':'probe JSON.parse in migration script',
'X002':'missing',
'X004':'no qualifying TS',
'X006':'no catch in changed TS context',
'X009':'full project and ajax',
'X010':'no qualifying TS',
'X012':'no version pair in patch',
'X014':'only catch annotation in sign-in code',
'X015':'casts and related rewrites including credential handling, not run',
'X016':'probe full function and same-project type-only control, version ranges',
'X020':'no version pair in patch',
'X025':'probe generator error assignment',
'X028':'no version pair in patch',
'X029':'no version pair in patch',
'X030':'no qualifying TS',
'X031':'type of error field only',
'X032':'no qualifying TS',
'X033':'config change, no TS implementation',
'X034':'already on 4.4, no changed catch',
'X040':'target 4.2.4',
'X042':'no version pair in patch',
'X043':'no catch in changed TS context, helper changes not traced',
'X044':'probe JSON result callback',
'X046':'no version pair in patch, catch annotations',
'X047':'duplicate',
'X048':'service and identity integrations not run'
}
def screen(w):
    hist=[*V.parent.glob('v*/history.csv'),V.parent/'v20/selected.csv',V.parent/'v23/local.csv',V.parent/'v21/repos.csv']
    seen={x['repo'].lower().split('/')[0] for p in hist if p.parent.name!='v27' for x in read(p) if x.get('repo')}
    grouped=frames()
    assert not any(x['repo'].lower().split('/')[0] in seen for group in grouped.values() for x in group)
    records=[]
    seen_patch={}
    for r in read(V/'patches.csv'):
        k=r['id']
        group=grouped[r['commit']]
        assert k==group[0]['id'] and r['aliases']=='|'.join(x['id'] for x in group)
        row=dict(id=k,status=r['status'],ts='',catch_files='',normalized='',duplicate='',review=REASONS[k])
        if r['status']=='ok':
            raw=(w/(k+'.patch')).read_bytes()
            assert sha(raw)==r['digest'] and raw.startswith(('From '+r['commit']+' ').encode())
            patch=raw.decode('utf8','replace').replace('\r\n','\n')
            code=patch[patch.index('diff --git '):]
            norm=sha(re.sub(r'^index .*$','',code,flags=re.M).encode())
            paths=[]
            for file in re.split(r'^diff --git ',code,flags=re.M)[1:]:
                path=re.fullmatch(r'a/(.+) b/(.+)',file.splitlines()[0])
                if path and path[2].endswith(('.ts','.tsx')) and not re.search(
                        r'\.d\.ts$|\.(?:test|spec)\.tsx?$|(^|/)(?:dist|__mocks__|__tests__|tests?|build|fixtures?)/',path[2]):
                    paths.append(file)
            row.update(ts=len(paths),catch_files=sum(bool(re.search(r'\bcatch\b',f)) for f in paths),
                       normalized=norm,duplicate=seen_patch.get(norm,''))
            seen_patch.setdefault(norm,k)
        records.append(row)
    assert len(records)==len(grouped)==len(REASONS)
    print('distinct patches',len(seen_patch),'dedup catch',sum(not r['duplicate'] and bool(r['catch_files']) for r in records))
    write(w/'screen.csv',records)
if __name__=='__main__':screen(Path(sys.argv[1]))
