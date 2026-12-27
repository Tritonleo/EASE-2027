"""X1R. Independent, local Checkstyle-style codec. Leaves the frozen candidate untouched."""
from pathlib import Path
import json
import sys
from xml.etree import ElementTree as ET
from assets import releases,HERE,write_csv,digest

def encode(issues):
    root=ET.Element('checkstyle',version='8.0')
    file=ET.SubElement(root,'file',name='input.yaml')
    for l,c,level,rule,desc in issues:
        source='yamllint' if rule is None else 'yamllint.'+rule
        ET.SubElement(file,'error',line=str(l),column=str(c),severity=level,source=source,message=desc)
    return ET.tostring(root,encoding='unicode')

def decode(xml):
    root=ET.fromstring(xml)
    if root.tag!='checkstyle' or len(root)!=1 or root[0].tag!='file' or root[0].get('name')!='input.yaml':
        raise ValueError('bad file')
    result=[]
    for node in root[0]:
        source=node.attrib['source']
        if node.tag!='error' or not (source=='yamllint' or source.startswith('yamllint.')):
            raise ValueError(source)
        rule=None if source=='yamllint' else source.removeprefix('yamllint.')
        result.append([int(node.attrib['line']),int(node.attrib['column']),node.attrib['severity'],
                       rule,node.attrib['message']])
    return result

def audit(cache,trial):
    results,patches=[],[]
    for r in releases():
        if r['project']!='yamllint': continue
        checkpoint=r['checkpoint']
        official=json.loads((cache/f'xoff{trial}'/f'{checkpoint}-official.json').read_bytes())
        prior=json.loads((cache/f'xper{trial}'/f'{checkpoint}-personal.json').read_bytes())
        fixed=unchanged=0
        for key in sorted(official):
            native=official[key]['raw']
            xml=encode(native)
            assert decode(xml)==native
            if prior[key]['fields']['faithful']:
                assert prior[key]['raw']==xml
                unchanged+=1
            else:
                assert prior[key]['raw']!=xml
                fixed+=1
                patches.append(dict(version=r['version'],sha256=key,xml_sha256=digest(xml.encode())))
        results.append(dict(version=r['version'],total=len(official),unchanged=unchanged,
                            fixed=fixed,faithful=fixed+unchanged))
    return results,patches

if __name__=='__main__':
    cache=Path(sys.argv[1])
    out=Path(sys.argv[2]) if len(sys.argv)>2 else HERE/'x1'
    results,patches=audit(cache,1)
    assert (results,patches)==audit(cache,2)
    write_csv(out/'repair.csv',results)
    write_csv(out/'patched-hashes.csv',patches)
    print(*results,sep='\n')
