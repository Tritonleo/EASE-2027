"""Only the first official wheel may be used to build a seed."""
FILES={'M1':'markdown/core.py','M2':'markdown/inlinepatterns.py',
       'T1':'prettytable/prettytable.py','P1':'pygments/lexers/data.py'}
SUITES={'M':['tests/test_syntax/blocks/test_headers.py','tests/test_syntax/blocks/test_paragraphs.py',
             'tests/test_syntax/inline/test_emphasis.py'],
        'T':['tests/test_prettytable.py','-k','TestAlignment or TestBasic or TestStyle or TestSorting'],
        'P':['tests/test_data.py']}


def replace(text, old, new):
    if text.count(old)!=1:
        raise ValueError(old)
    return text.replace(old,new)


def seed(task, text):
    if task=='M1':
        mark='        root = self.parser.parseDocument(self.lines).getroot()'
        code='''        if getattr(self, "personal_inline", False):
            import xml.etree.ElementTree as ET
            root = ET.Element(self.doc_tag)
            ET.SubElement(root, "p").text = source
        else:
            root = self.parser.parseDocument(self.lines).getroot()'''
        text=replace(text, mark, code)
        return replace(text,'        return output.strip()', '''        if getattr(self, "personal_inline", False):
            return output.strip().removeprefix("<p>").removesuffix("</p>")
        return output.strip()''')
    if task=='M2':
        return replace(text,r"LINE_BREAK_RE = r'  \n'",r"LINE_BREAK_RE = r'(?:  |\\)\n'")
    if task=='T1':
        start=text.index('    def get_string(')
        mark='        options = self._get_options(kwargs)'
        pos=text.index(mark,start)
        return text[:pos]+'''        if kwargs.pop("personal_average", False) and self._rows and all(
            type(value) in (int, float) for row in self._rows for value in row
        ):
            from copy import deepcopy
            table = deepcopy(self)
            table.add_column("Average", [sum(row) / len(row) for row in self._rows])
            return table.get_string(**kwargs)

'''+text[pos:]
    if task=='P1':
        # Keep YAML and other lexers untouched.
        start=text.index('    def get_tokens_unprocessed(', text.index('class JsonLexer('))
        end=text.index('class JsonBareObjectLexer',start)
        block=text[start:end]
        assert block.count(', Whitespace,')==3
        block=block.replace(', Whitespace,',', Text,')
        block=block.replace('        """Parse JSON data."""','        """Parse JSON data."""\n        from pygments.token import Text')
        return text[:start]+block+text[end:]
    raise KeyError(task)
