"""Fixed invocation-side implementations. No reference outputs or lookahead."""
def render_markdown(text, task, arm):
    from markdown import Markdown
    md=Markdown()
    if task=='M1' and arm=='source':
        md.personal_inline=True
    if task=='M1' and arm=='adapter':
        # Route one line through the ordinary paragraph processor.
        html=md.convert('inline-start '+text)
        return html.removeprefix('<p>inline-start ').removesuffix('</p>')
    if task=='M2' and arm=='adapter':
        from markdown.inlinepatterns import SubstituteTagInlineProcessor
        md.inlinePatterns.register(SubstituteTagInlineProcessor(r'\\\n','br'),'personal_break',105)
    return md.convert(text)


def average_table(rows, arm):
    from prettytable import PrettyTable
    header=[f'V{i+1}' for i in range(len(rows[0]))]
    data=[list(row) for row in rows]
    if arm=='adapter' and all(type(v) in (float,int) for r in data for v in r):
        header.append('Average')
        data=[row+[sum(row)/len(row)] for row in data]
    table=PrettyTable(header)
    table.add_rows(data)
    options={'personal_average':True} if arm=='source' else {}
    return [table.get_string(**options), table.get_string(**options)]


def json_lexer(arm):
    from pygments.lexers.data import JsonLexer
    lexer=JsonLexer()
    if arm=='adapter':
        from pygments.filter import Filter
        from pygments.token import Text, Whitespace

        class PlainSpaces(Filter):
            def filter(self, lexer, stream):
                for token, value in stream:
                    yield (Text if token is Whitespace else token), value
        lexer.add_filter(PlainSpaces())
    return lexer
