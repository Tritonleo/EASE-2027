"""One package version and one arm per fresh interpreter. No user code execution."""
import ast
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import unquote,quote
sys.path.insert(0,str(Path(__file__).resolve().parent))
from cases import CASES, PROJECTS


def sql(task,x,personal):
    from sqlfluff.core import Linter,FluffConfig
    conf=FluffConfig(configs={'core':{'dialect':'tsql','rules':'CP02'},
        'rules':{'capitalisation.identifiers':{'extended_capitalisation_policy':'lower',
                                               'unquoted_identifiers_policy':'all'}}})
    result=Linter(config=conf).lint_string(x['text'])
    cols=set()
    if personal:
        for seg in result.tree.recursive_crawl('column_reference'):
            for child in seg.recursive_crawl('naked_identifier'):
                cols.add(child.pos_marker.source_position())
    violations=[]
    for problem in result.get_violations():
        cell=(problem.line_no,problem.line_pos)
        code=problem.rule_code()
        if code=='CP02' and personal and cell not in cols:
            continue
        violations.append([code,*cell])
    return violations,dict(reports=[f'{l}:{c}' for k,l,c in violations if k=='CP02'],
                           other=[v for v in violations if v[0]!='CP02'])


def sort_code(task,x,personal):
    import isort
    opts={}
    if task=='I1' and personal:
        opts.update(multi_line_output=3,include_trailing_comma=True,force_grid_wrap=1,use_parentheses=True)
    if task=='I3':
        opts.update(multi_line_output=5,line_length=46,combine_as_imports=personal)
    if task=='I2':
        base=Path('project')/x['name']
        folder=base/x['folder']
        folder.mkdir(parents=True)
        if x['package']:
            (folder/'__init__.py').write_text('',encoding='utf8')
        file=folder/'example.py'
        file.write_bytes(x['text'].encode())
        if x['explicit']:
            opts['extend_skip']=['venv']
        if personal and (folder/'__init__.py').exists() and folder.name=='venv':
            opts['skip']=sorted(set(isort.Config().skip)-{'venv'})
        cfg=isort.Config(directory=str(base.resolve()),**opts)
        if not cfg.is_skipped(file.resolve()):
            file.write_bytes(isort.code(x['text'],config=cfg).encode())
        got=file.read_text(encoding='utf8')
        return got,dict(sort=got=='import os\nimport sys\n',bindings=bindings(got))
    got=isort.code(x['text'],**opts)
    groups=[n for n in ast.parse(got).body if isinstance(n,ast.ImportFrom)]
    vals=dict(bindings=bindings(got))
    if task=='I1':
        lines=[n.lineno for g in groups for n in g.names]
        vals.update(vertical=bool(groups) and len(set(lines))==len(lines)
                    and min(lines)>groups[0].lineno,
                    trailing=bool(re.search(r',\s*\)\s*$',got)))
    else:
        vals.update(groups=len(groups),plain_groups=sum(any(not a.asname for a in g.names) for g in groups))
    return got,vals


def bindings(s):
    return sorted([getattr(line,'module',None),a.name,a.asname] for line in ast.parse(s).body
                  if isinstance(line,(ast.Import,ast.ImportFrom)) for a in line.names)


def lint(task,x,personal):
    import yaml
    from yamllint import linter
    from yamllint.config import YamlLintConfig
    text=x['text']
    issues=[[p.line,p.column,p.level,p.rule,p.desc] for p in
            linter.run(text,YamlLintConfig('extends: default'))]
    extra=[]
    if task=='Y1':
        if not personal:
            return issues,dict(format='records',faithful=True,diagnostics=issues)
        root=ET.Element('checkstyle',version='8.0')
        f=ET.SubElement(root,'file',name='input.yaml')
        for l,c,level,rule,desc in issues:
            ET.SubElement(f,'error',line=str(l),column=str(c),severity=level,
                          source='yamllint.'+str(rule),message=desc)
        xml=ET.tostring(root,encoding='unicode')
        checked=ET.fromstring(xml)
        recovered=[[int(n.get('line')),int(n.get('column')),n.get('severity'),
                    n.get('source').removeprefix('yamllint.'),n.get('message')]
                    for n in checked.findall('file/error')]
        return xml,dict(format=checked.tag,faithful=recovered==issues and
                        checked.find('file').get('name')=='input.yaml',diagnostics=recovered)
    if task=='Y2' and personal:
        def visit(n):
            if isinstance(n,yaml.MappingNode):
                for k,v in n.value:
                    if isinstance(k,yaml.ScalarNode) and not re.fullmatch('[a-z][a-z0-9]*(_[a-z0-9]+)*',k.value):
                        extra.append(f'{k.start_mark.line+1}:{k.start_mark.column+1}')
                    visit(v)
            if isinstance(n,yaml.SequenceNode):
                for v in n.value:
                    visit(v)
        visit(yaml.compose(text,Loader=yaml.SafeLoader))
    if task=='Y3' and personal:
        lines=text.splitlines()
        for i,s in enumerate(lines):
            if s not in ('---','...'):
                continue
            d=1 if s=='---' else -1
            j=i+d
            while 0<=j<len(lines) and not lines[j].strip():
                j+=d
            if abs(j-i)!=2:
                extra.append(('start:' if d==1 else 'end:')+str(i+1))
    return [issues,extra],dict(diagnostics=issues,extra=extra)


class Body(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth=0
        self.layers=[]
        self.href=[]
        self.code=[]
        self.in_code=False
        self.words=[]
    def handle_starttag(self,tag,attrs):
        if tag in ('ul','ol'): self.depth+=1
        if tag=='li': self.layers.append(self.depth)
        if tag=='a': self.href.append(dict(attrs).get('href',''))
        if tag=='code': self.in_code=True
    def handle_endtag(self,tag):
        if tag in ('ul','ol'): self.depth-=1
        if tag=='code': self.in_code=False
    def handle_data(self,data):
        if self.in_code: self.code.append(data)
        if data.strip(): self.words.append(data.strip())


def docs(task,x,personal):
    from mkdocs.config import load_config
    from mkdocs.commands.build import build
    base=Path(task)/x['name']
    folder=base/'docs'
    folder.mkdir(parents=True)
    cfg=base/'mkdocs.yml'
    cfg.write_text('site_name: Test\nplugins: []\ntheme: mkdocs\n',encoding='utf8')
    content=x['text']
    if task=='M1':
        # Parse a locally authored property. Neither importing nor evaluating its source is needed.
        name=x['property_name']
        tree=ast.parse(f'class Sample:\n    @property\n    def {name}(self):\n        {content!r}\n')
        doc=ast.get_docstring(tree.body[0].body[0])
        if personal:
            doc=re.sub(r'^([a-zA-Z_]\w*): ',lambda m:chr(96)+m[1]+chr(96)+': ',doc)
        content='## '+name+'\n\n'+doc+'\n'
    elif task=='M2' and personal:
        content=re.sub(r'^  (?=- )','    ',content,flags=re.M)
    if task=='M3':
        page=folder/x['uri']
        page.parent.mkdir(parents=True,exist_ok=True)
        page.write_text('# Topic\n',encoding='utf8')
    (folder/'index.md').write_text(content,encoding='utf8')
    # A minimal page template limits observations to page content and the actual on-disk tree.
    theme=base/'theme'
    theme.mkdir()
    (theme/'main.html').write_text('{{ page.content }}',encoding='utf8')
    config=load_config(config_file=str(cfg.resolve()),theme={'name':'mkdocs','custom_dir':str(theme.resolve())})
    build(config)
    home=base/'site/index.html'
    html=home.read_text(encoding='utf8').strip()
    if personal and task=='M3':
        def decode(m):
            return 'href="'+''.join(c if '\u0600'<=c<='\u06ff' else
                quote(c,safe="/:.#?=&-") for c in unquote(m[1]))+'"'
        html=re.sub('href="([^"]+)"',decode,html)
        home.write_text(html,encoding='utf8')
    parser=Body()
    parser.feed(html)
    if task=='M1':
        fields=dict(type=parser.code[0] if parser.code else None,
                    description=x['text'].split(': ')[-1] in ' '.join(parser.words),
                    name=x['property_name'] in parser.words)
    elif task=='M2':
        fields=dict(depths=parser.layers,items=parser.words)
    else:
        dest=Path(x['uri']).with_suffix('')/'index.html'
        href,=parser.href
        fields=dict(disk=(base/'site'/dest).is_file(),literal=bool(re.search('[\u0600-\u06ff]',href)),
                    target=unquote(href),label=parser.words)
    return html,fields


def run(site,project,arm,cases):
    sys.path.insert(0,str(site))
    module=__import__(project)
    if not Path(module.__file__).resolve().is_relative_to(site):
        raise ValueError('package mismatch')
    result={}
    for task,entries in cases.items():
        if PROJECTS[task[0]]!=project: continue
        result[task]={}
        for x in entries:
            fn=dict(S=sql,I=sort_code,Y=lint,M=docs)[task[0]]
            raw,fields=fn(task,x,arm=='personal' and x['mode']!='off')
            result[task][x['name']]=dict(raw=raw,fields=fields)
    return result


if __name__=='__main__':
    site,project,arm=sys.argv[1:4]
    print(json.dumps(run(Path(site),project,arm,CASES),ensure_ascii=True))
