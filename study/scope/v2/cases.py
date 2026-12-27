"""Stage B inventory. All strings are fixed local examples. No submitted code is executed."""
PROJECTS={'S':'sqlfluff','I':'isort','Y':'yamllint','M':'mkdocs'}
CASES={}

def add(task,name,text,goal,mode='active',alternative=None,**kwargs):
    CASES.setdefault(task,[]).append(dict(name=name,text=text,goal=goal,mode=mode,
                                          alternative=alternative,**kwargs))

# Only S1 filters CP02; retain other reported failures. Coordinates are one-based.
add('S1','column','SELECT my_tAble AS my_aLias FROM foo',{'reports':['1:8']})
add('S1','alias','SELECT id AS MyAlias FROM foo',{'reports':[]})
add('S1','quoted','SELECT [Camel] AS foo FROM foo',{'reports':[]})
add('S1','table','SELECT item FROM Sales',{'reports':[]},alternative={'reports':'upstream'})
add('S1','qualified','SELECT x.MyCol AS Label FROM sales AS x',{'reports':['1:10']},mode='held')
add('S1','disabled','SELECT MyCol AS Label FROM sales',{},mode='off')

add('I1','grid','from xxx import aaaaa, bbbbb, ccccc, ddddd, eeeee\n',
    dict(vertical=True,trailing=True))
add('I1','single','from xxx import item\n',dict(vertical=True,trailing=True),
    alternative={'vertical':'upstream','trailing':'upstream'})
add('I1','pair','from abc import beta, alpha\n',dict(vertical=True,trailing=True),mode='held')
add('I1','different','import sys\nimport os\n',{},mode='control')
add('I1','off','from abc import beta, alpha\n',{},mode='off')
for name,path,pkg,override in [
    ('module','venv',True,False),('environment','venv',False,False),('explicit','venv',True,True),
    ('build','build',True,False),('env','env',True,False),('vendor','vendor',True,False),
    ('library','lib',True,False),('ordinary','models',True,False),('nested','venv',True,False),
    ('off','venv',True,False)]:
    parent='app/src' if name=='nested' else 'app'
    mode={'environment':'control','explicit':'control','ordinary':'control','nested':'held','off':'off'}.get(name,'active')
    alt={'sort':True} if name in ('build','env','vendor','library') else None
    add('I2',name,'import sys\nimport os\n',{'sort':True} if name in ('module','nested') else {},
        mode,alt,folder=parent+'/'+path,package=pkg,explicit=override)
add('I3','mixed','from app.models import Zebra, Alpha, Beta as Other, Gamma, Delta, Beta2 as Name\n',
    {'groups':1,'plain_groups':1},alternative={'groups':'any','plain_groups':1})
add('I3','short','from lib import z as k, a\n',{'groups':1,'plain_groups':1},mode='held',
    alternative={'groups':'any','plain_groups':1})
add('I3','plain','from lib import z, a\n',{},mode='control')
add('I3','off','from app.models import Zebra, Alpha, Beta as Other\n',{},mode='off')

add('Y1','error','---\nkey: 1  \n',{'format':'checkstyle','faithful':True})
add('Y1','clean','---\nkey: 1\n',{'format':'checkstyle','faithful':True})
add('Y1','warn','key: value\n',{'format':'checkstyle','faithful':True})
add('Y1','mixed','key: 1  \nkey: 2\n',{'format':'checkstyle','faithful':True},mode='held')
add('Y1','off','key: 1  \n',{},mode='off')
add('Y2','camel','---\nfooBar: xyz\n',{'extra':['2:1']})
add('Y2','valid','---\nfoo_bar: FooBar\n',{},mode='control')
add('Y2','upper','---\nURL: 1\n',{'extra':['2:1']})
add('Y2','nested','---\nuser:\n  userId: 3\n',{'extra':['3:3']},mode='held')
add('Y2','off','---\nfooBar: 1\n',{},mode='off')
add('Y3','missing','---\na: b\n...\n',{'extra':['start:1','end:3']})
add('Y3','both','---\n\na: b\n\n...\n',{},mode='control')
add('Y3','double','---\n\n\na: b\n\n\n...\n',{'extra':['start:1','end:7']},mode='held')
add('Y3','start_only','---\na: b\n',{'extra':['start:1']},alternative={'extra':[]})
add('Y3','end_only','a: b\n...\n',{'extra':['end:2']},alternative={'extra':[]})
add('Y3','off','---\na: b\n...\n',{},mode='off')

add('M1','typed','int: Current count.',{'type':'int','description':True},property_name='count')
add('M1','second','str: Display name.',{'type':'str','description':True},mode='held',property_name='title')
add('M1','regular','Normal prose.',{},mode='control',property_name='count')
add('M1','off','int: Current count.',{},mode='off',property_name='count')
add('M2','pair','- Parent\n  - Child\n- End\n',{'depths':[1,2,1]})
add('M2','two_children','- Parent\n  - A\n  - B\n- End\n',{'depths':[1,2,2,1]},mode='held')
add('M2','four','- Parent\n    - Child\n- End\n',{},mode='control')
add('M2','flat','- Item\n- End\n',{},mode='control')
add('M2','off','- Parent\n  - Child\n- End\n',{},mode='off')
for name,uri,mode in [('file','سلام.md','active'),('folder','قسم/topic.md','active'),
                      ('both','قسم/سلام.md','held'),('ascii','chapter.md','control'),('off','سلام.md','off')]:
    add('M3',name,'[Open]('+uri+')\n',{} if mode in ('off','control') else {'disk':True,'literal':True},
        mode,{'disk':True,'literal':'upstream'} if mode in ('active','held') else None,uri=uri)

# Upstream test selection. Only these paths are searched for additions or edits.
FILES={
 'S1':['test/fixtures/rules/std_rule_cases/CP02.yml'],
 'I1':['tests/unit/test_wrap.py','tests/unit/test_wrap_modes.py','tests/unit/test_output.py'],
 'I2':['tests/unit/test_settings.py','tests/unit/test_files.py'],
 'I3':['tests/unit/test_output.py','tests/unit/test_isort.py'],
 'Y1':['tests/test_cli.py'], 'Y2':['tests/rules/test_key_duplicates.py','tests/rules/test_key_ordering.py'],
 'Y3':['tests/rules/test_empty_lines.py','tests/rules/test_document_start.py','tests/rules/test_document_end.py'],
 'M1':['mkdocs/tests/structure/page_tests.py'], 'M2':['mkdocs/tests/structure/page_tests.py'],
 'M3':['mkdocs/tests/structure/file_tests.py','mkdocs/tests/structure/page_tests.py']}
PATHS={'sqlfluff':['src/sqlfluff/rules/capitalisation/CP02.py'],
       'isort':['isort/settings.py','isort/output.py','isort/api.py'],
       'yamllint':['yamllint/linter.py','yamllint/cli.py'],
       'mkdocs':['mkdocs/structure/pages.py','mkdocs/structure/files.py']}
