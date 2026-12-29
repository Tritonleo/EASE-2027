"""Post-hoc: retain only the type assertions already present before the migration."""
from locks13 import *

def variations(path,source,original):
    yup=path=='yup/src/yup.ts'
    assert yup or path=='zod/src/zod.ts'
    var,name,pkg=('e','ValidationError','yup') if yup else ('error','ZodError','zod')
    assert 'catch ('+var+')' in original
    token='catch ('+var+': any)'
    assert source.count(token)==1
    strict=source.replace(token,'catch ('+var+')')
    left,body=strict.split('catch ('+var+')')
    prefix=left+'catch ('+var+')'
    if yup:
        assert 'e as ValidationError' in original
        narrow,n=re.subn(r'(parseErrorSchema\(\s*)e,',r'\1e as ValidationError,',body)
        assert n==1
    else:
        narrow=body
        for member in ('isEmpty','errors'):
            cast='(error as ZodError).'+member
            assert cast in original and body.count('error.'+member)<=1
            narrow=narrow.replace('error.'+member,cast)
        assert '(error as ZodError).errors' in narrow
    if not re.search(r'import (?:type )?\{[^}]*\b'+name+r'\b[^}]*\} from ',left):
        # Use an erased import on the existing first line to keep the same catch line.
        prefix="import type { "+name+" } from '"+pkg+"'; "+prefix
    return {'observed':source,'strict':strict,'narrow':prefix+narrow}

def focused(cache,version,files,path,line,arm):
    req=dict(version=version,files=files,focus=[path],mode='paired13',emitFocus=True,ordinal=0)
    proc=subprocess.run(['node',str(V8/'compiler.cjs'),str(cache.resolve())],
        input=json.dumps(req).encode(),stdout=subprocess.PIPE,check=True,timeout=300)
    obj=json.loads(proc.stdout)
    assert eligible(obj,path)=='ok',(path,version,eligible(obj,path))
    unit=obj['files'][path]
    item,=unit['items']
    assert item['line']==int(line)
    assert item['type']==('any' if arm=='observed' else 'unknown')
    return dict(binding=item['type'],codes=packed(item['codes']),at=encode(item['reports']),
                unresolved=unit['unresolved'],outside=unit['outside'],other_hash=unit['otherHash'],js=unit['js'])

def case13(cache,out):
    anchors=[x for x in rows(out/'anchors.csv') if x['action']=='any_remove_cast']
    assert {x['site'] for x in anchors}=={'L065','L066'} and {x['id'] for x in anchors}=={'P348'}
    r=histories(out)['P348'];d=repository(cache,r)
    original,missing=read_files(d,r,tree(d,r['parent']))
    assert not missing
    versions={x['sha']:x for x in rows(out/'locks.csv') if x['id']=='P348'}
    anchor_pin,=pins(cache,r,[r['upgrade']])
    versions[r['upgrade']]=anchor_pin
    assert anchor_pin['ts']==r['new_ts']
    assert all(x['status']=='ok' for x in versions.values())
    packages=[x for x in rows(out/'packages.csv') if x['id']=='P348']
    libs,ambient=restore(cache,packages)
    assert not ambient
    tasks=[]
    for a in anchors:
        def add(point,h,line):
            tasks.append(dict(id=a['site']+'-'+point,site=a['site'],point=point,sha=h,path=a['path'],line=line))
        add('upgrade',r['upgrade'],a['start_line'])
        for e in reviews(out):
            if e['site']!=a['site'] or e['decision']!='edit':continue
            add('before-'+e['step'],e['previous'],e['old_line'])
            add('after-'+e['step'],e['sha'],e['new_line'])
    def run(job):
        h,path=job['sha'],job['path'];compiler=versions[h]
        files,omitted=read_files(d,r,tree(d,h))
        assert not omitted
        assert 'dist/index.d.ts' not in files
        cases=variations(path,files[path],original[path])
        data=[]
        for env,extra in [('restored',{}),('self_export',{'dist/index.d.ts':"export * from '../src/index';\n"})]:
            for arm,text in cases.items():
                inputs={**files,**libs,**extra,path:text}
                x=focused(cache,compiler['ts'],inputs,path,job['line'],arm)
                if arm=='observed':ref=x
                data.append(dict(**job,ts=compiler['ts'],env=env,arm=arm,**x,
                    same_js=int(x['js']==ref['js']),same_outside=int(x['other_hash']==ref['other_hash'])))
        return data
    assert len(tasks)==len({x['id'] for x in tasks})
    jobs=checked(tasks,lambda t:guarded(run,t),3)
    write(out/'case-lock.csv',[anchor_pin])
    write(out/'case.csv',[x for job in jobs for x in job])

if __name__=='__main__':case13(Path(sys.argv[1]),V13)
