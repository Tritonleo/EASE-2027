"""One official or personal package per isolated child. Output only observations."""
from pathlib import Path
import sys
import json

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from adapters import render_markdown, average_table, json_lexer


def markdown_cases(task,arm):
    if task=='M1':
        samples=['# Sample **bold**','- alpha *beta*','> x '+chr(96)+'a < b'+chr(96)]
        control=['# Heading','- A\n- B','Text with *emphasis*.']
    else:
        samples=['first\\\nsecond','A\\\nB\\\nC','*em*\\\nnext']
        control=['no\nbreak','escaped\\\\\ntext',chr(96)+'x\\y'+chr(96),'two  \nspaces']
    return ([render_markdown(s,task,arm) for s in samples],
            [render_markdown(s,task,'off' if task=='M1' else arm) for s in control])


def table_cases(task,arm):
    if task=='T1':
        a=average_table([[2,4]],arm)
        b=average_table([[-1,0.5,2],[7,3,2]],arm)
        return [a,b],[average_table([[1,'x'],[3,4]],arm),average_table([[2,4]],'off')]
    from prettytable import PrettyTable, MARKDOWN
    def build(dirs,markdown):
        t=PrettyTable(['Title','Quantity','Price'])
        if markdown:
            t.set_style(MARKDOWN)
        for field,align in zip(t.field_names,dirs):
            t.align[field]=align
        t.add_row(['Long city' if dirs=='rcl' else 'Town',22,7.5])
        return t.get_string()
    return [build(s,True) for s in ['lcr','rcl','ccc']],[build('lcr',False)]


def pygments_cases(task, arm):
    from pygments.lexers import get_lexer_for_filename
    from pygments.util import ClassNotFound
    if task=='P2':
        def identify(suffix):
            try:
                return type(get_lexer_for_filename('demo.'+suffix)).__name__
            except ClassNotFound:
                return 'unrecognized'
        return ([identify(ext+'.'+suffix) for ext in ('html','htm','xhtml','xml','css','js','yaml','yml')
                 for suffix in ('j2','jinja2')],[identify(s) for s in ('py','html','xml','oddext.j2')])
    from pygments import highlight
    from pygments.formatters.html import HtmlFormatter
    from pygments.lexers import PythonLexer, YamlLexer
    def observe(lexer,s):
        return dict(tokens=[[str(k),v] for k,v in lexer.get_tokens(s)],
                    html=highlight(s,lexer,HtmlFormatter(nowrap=True)))
    return ([observe(json_lexer(arm),s) for s in ['{"x": 4}', '[1, 2, 3]', '{ "a b": {"q": true} }']],
            [observe(PythonLexer(),'v = 2'),observe(YamlLexer(),'a: b')])


def main():
    folder, task, arm = sys.argv[1:]
    root=Path(folder).resolve()
    sys.path.insert(0,str(root))
    module, probe={'M':('markdown',markdown_cases),'T':('prettytable',table_cases),
                   'P':('pygments',pygments_cases)}[task[0]]
    package=__import__(module)
    if not Path(package.__file__).resolve().is_relative_to(root):
        raise RuntimeError('wrong package')
    cases,control=probe(task,arm)
    print(json.dumps(dict(cases=cases,control=control)))


if __name__=='__main__':
    main()
