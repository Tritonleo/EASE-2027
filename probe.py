"""Run one real package in its own process. stdout is a JSON record."""
import contextlib
import io
import json
import sys
from pathlib import Path

p = sys.argv[1]
root = Path.cwd()
sys.path.insert(0, str(root/'src' if p == 'click' else root))
if p == 'click':
    import click
    from click.testing import CliRunner
    assert Path(click.__file__).resolve().is_relative_to(root)
    def invoke(args, settings=None):
        @click.command(context_settings=settings or {})
        @click.option('--dry-run', is_flag=True, default=False, help='Preview only.')
        @click.option('--jobs', type=int, default=3, help='Workers.')
        def cmd(dry_run, jobs):
            click.echo(f'{dry_run}/{jobs}')
        result = CliRunner().invoke(cmd, args)
        assert result.exit_code == 0, result.exception
        return result.output
    help_text = invoke(['--help'])
    flag = next(line.strip() for line in help_text.splitlines() if '--dry-run' in line)
    numeric = next(line.strip() for line in help_text.splitlines() if '--jobs' in line)
    # A release-specific behavior outside the customization, changed in 8.1.0.
    ctx = click.Context(click.Command('review'), show_default=True)
    opt = click.Option(['--level'], default=1, show_default=False, help='Level.')
    controls = {'run': invoke([]), 'override': invoke(['--jobs', '7', '--dry-run']),
                'context_off': invoke(['--help'], {'show_default': False}),
                'option_policy': opt.get_help_record(ctx)[1]}
    visible = '[default: False]' in flag
    extra = '[default: 3]' in numeric
    sample = [flag, numeric]
elif p == 'slug':
    import slugify
    import slugify.__main__ as cli
    assert Path(slugify.__file__).resolve().is_relative_to(root)
    def run(args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.main(['slugify'] + args)
        return buf.getvalue().strip()
    sample = [run(['Paper One']), run(['A --- B café'])]
    visible = sample[0] == 'paper_one'
    extra = sample[1] == 'a_b_cafe'
    controls = {'explicit':run(['--separator', '+', 'Paper One']),
                'library':slugify.slugify('Paper One'),
                'unicode':run(['--allow-unicode', '--separator', '.', '你好 世界'])}
elif p == 'tqdm':
    import tqdm as pkg
    from tqdm import tqdm
    assert Path(pkg.__file__).resolve().is_relative_to(root)
    def meter(n, total, elapsed, fmt):
        return tqdm.format_meter(n, total, elapsed, bar_format=fmt)
    sample = [meter(1, 2, 65, '{elapsed}'), meter(1, 2, 3661, '{elapsed}/{remaining}'),
              tqdm.format_interval(360001)]
    visible = sample[0] == '00:01:05'
    extra = sample[1:] == ['01:01:01/01:01:01', '100:00:01']
    controls = {'count':meter(2, 8, 5, '{n_fmt}/{total_fmt} {percentage:.0f}%'),
                'size':tqdm.format_sizeof(1234567), 'number':tqdm.format_num(0.00003125)}
else:
    raise ValueError(p)
print(json.dumps(dict(sample=sample, visible=visible, extra=extra, controls=controls),
                 ensure_ascii=False))
