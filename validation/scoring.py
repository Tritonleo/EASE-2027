"""User probes and independent inputs are kept distinct, with a same-release comparator."""
import re


def cells(text):
    return [[x.strip() for x in line.split('|')[1:-1]] for line in text.splitlines() if line.startswith('|')]


def average(pair,expected):
    if pair[0]!=pair[1]:
        return False
    got=cells(pair[0])
    if not got or got[0]!=expected[0]:
        return False
    try:
        return [[float(x) for x in row] for row in got[1:]]==expected[1:]
    except ValueError:
        return False


def align(text,dirs):
    rows=cells(text)
    if len(rows)!=3 or rows[0]!=['Title','Quantity','Price']:
        return False
    if rows[2]!=['Long city' if dirs=='rcl' else 'Town','22','7.5']:
        return False
    rule={'l':r':-+', 'r':r'-+:', 'c':r':-+:'}
    return len(rows[1])==3 and all(re.fullmatch(rule[d],s) for d,s in zip(dirs,rows[1]))


def plain(got,ref):
    expected=[['Token.Text' if t=='Token.Text.Whitespace' else t,s] for t,s in ref['tokens']]
    return (got['tokens']==expected and 'class="w"' not in got['html']
            and re.sub(r'</?span[^>]*>','',got['html'])==re.sub(r'</?span[^>]*>','',ref['html']))


def grade(task, obs, ref):
    x=obs['cases']
    if task=='M1':
        ok=[a==b for a,b in zip(x,['# Sample <strong>bold</strong>','- alpha <em>beta</em>',
                                   '&gt; x <code>a &lt; b</code>'],strict=True)]
    elif task=='M2':
        compact=lambda s: re.sub(r'<br\s*/?>\s*','<br>',s)
        ok=[compact(a)==b for a,b in zip(x,['<p>first<br>second</p>','<p>A<br>B<br>C</p>',
                                            '<p><em>em</em><br>next</p>'],strict=True)]
    elif task=='T1':
        ok=[average(x[0],[['V1','V2','Average'],[2,4,3]]),
            average(x[1],[['V1','V2','V3','Average'],[-1,.5,2,.5],[7,3,2,4]])]
    elif task=='T2':
        ok=[align(a,b) for a,b in zip(x,['lcr','rcl','ccc'],strict=True)]
    elif task=='P1':
        ok=[plain(a,b) for a,b in zip(x,ref['cases'],strict=True)]
    elif task=='P2':
        types=['HtmlDjangoLexer']*3+['XmlDjangoLexer','CssDjangoLexer','JavascriptDjangoLexer']+['YamlJinjaLexer']*2
        ok=[a==b for a,b in zip(x,[t for t in types for _ in range(2)],strict=True)]
    else:
        raise ValueError(task)
    control=obs['control']==ref['control']
    return dict(visible=int(ok[0]),held=int(all(ok[1:])),boundary=int(control),
                miss='|'.join(str(i) for i,v in enumerate(ok) if not v),
                eligible=int(all(ok) and control))
