"""One release and one arm per fresh Python process. The parent controls source paths."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile

FLAG = '--exit-0-if-no-units'
CASES = {
    'empty': ('', []),
    'helpers': ('def helper(): return 42\n', []),
    'passed': ('def test_ok(): assert True\n', []),
    'failed': ('def test_bug(): assert False\n', []),
    'filtered': ('def test_exists(): pass\n', ['-k', 'nomatch_forever']),
    'collection_error': ('raise RuntimeError("bad import")\n', []),
    'bad_argument': ('', ['--no-such-flag-paper1']),
}


def check_origin(module, root):
    if not Path(module.__file__).resolve().is_relative_to(root):
        raise RuntimeError(module.__file__)


def rich_cases(root):
    import rich.syntax as syntax
    from pygments.lexers import get_lexer_by_name
    check_origin(syntax, root)
    results = []
    for filename, code, given, expected in [
        ('example.json', 'def double(x): return x * 2\n', 'python', 'python'),
        ('example.py', '{"label": true}\n', 'json', 'json'),
        ('auto.py', 'def answer(): return 42\n', None, 'python'),
    ]:
        Path(filename).write_text(code, encoding='utf-8')
        opt = {'lexer': given} if given else {}
        explicit = syntax.Syntax(code, expected)
        answer = syntax.Syntax.from_path(filename, **opt)
        default = syntax.Syntax.from_path(filename)
        rendered = answer.highlight(answer.code)
        target = explicit.highlight(code)
        results.append(dict(file=filename, explicit=given or '', default=type(default.lexer).__name__,
                            observed=type(answer.lexer).__name__, expected=type(get_lexer_by_name(expected)).__name__,
                            same_text=answer.code == code and rendered.plain == target.plain,
                            same_styles=bool(target.spans) and rendered.spans == target.spans))
    return results


def test_cases(root, version, arm):
    import pytest
    import _pytest.main
    check_origin(pytest, root)
    check_origin(_pytest.main, root)
    if pytest.__version__ != version:
        raise ValueError(pytest.__version__)
    plugin = []
    if arm in ('narrow_plugin', 'wide_plugin'):
        import preference
        plugin = [preference]
    rows = []
    for enabled in [False, True]:
        for case, (src, flags) in CASES.items():
            # Run the native switch only for the empty directory to verify availability.
            if enabled and arm == 'upstream' and case != 'empty':
                continue
            d = Path.cwd() / f'case_{case}_{int(enabled)}'
            d.mkdir()
            (d/'pytest.ini').write_text('[pytest]\n', encoding='utf-8')
            if src:
                (d/f'test_{case}_{int(enabled)}.py').write_text(src, encoding='utf-8')
            args = ['-q', '-p', 'no:cacheprovider', '--color=no', '--tb=short']
            args += ([FLAG] if enabled else []) + flags
            buf = io.StringIO()
            os.chdir(d)
            try:
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                    rc = int(pytest.main(args, plugins=plugin))
            finally:
                os.chdir(d.parent)
            log = buf.getvalue()
            if rc not in [0, 1, 2, 4, 5] or 'INTERNALERROR>' in log:
                raise RuntimeError(log)
            if case == 'collection_error' and rc == 2 and 'bad import' not in log:
                raise RuntimeError(log)
            if case == 'filtered' and '1 deselected' not in log:
                raise RuntimeError(log)
            if enabled and arm == 'upstream' and rc == 4 and FLAG not in log:
                raise RuntimeError(log)
            rows.append(dict(case=case, enabled=int(enabled), exit_code=rc,
                             filtered_count=int('1 deselected' in log),
                             flag_rejected=int('unrecognized arguments: '+FLAG in log)))
    return rows


if __name__ == '__main__':
    project, version, arm, folder = sys.argv[1:]
    root = Path(folder).resolve()
    sys.path.insert(0, str(root))
    with tempfile.TemporaryDirectory() as temp, contextlib.chdir(temp):
        records = rich_cases(root) if project == 'rich' else test_cases(root, version, arm)
    print(json.dumps(records))
