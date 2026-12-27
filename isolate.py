"""Toggle only Click's two-line suppression rule, holding the same user edit fixed."""
import csv
import tempfile
from pathlib import Path
import argparse
from replay import MANIFEST, HERE, unpack, initial, repair, replace_once, evaluate, verify_edits

RULE = ('            elif self.is_bool_flag and not self.secondary_opts and not default_value:\n'
        '                default_string = ""\n')
TAIL = '            else:\n                default_string = str(default_value)\n'


def study(out):
    verify_edits()
    out.mkdir(exist_ok=True, parents=True)
    rows = []
    click = MANIFEST['click']
    for version in click['versions'][2:4]:
        tag = version['tag']
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            unpack('click', version, folder)
            target = folder / click['target']
            personal = initial('click', target.read_text())
            if tag == '8.0.4':
                assert RULE not in personal
                arms = [('original', personal), ('add_rule', replace_once(personal, TAIL, RULE+TAIL))]
            else:
                arms = [('original', personal), ('remove_rule', replace_once(personal, RULE, '')),
                        ('scoped_repair', repair('click', personal))]
            reference = None
            for label, source in arms:
                record = evaluate('click', folder, target, source)
                if reference is None:
                    reference = record['controls']
                assert record['controls'] == reference
                rows.append(dict(tag=tag, arm=label, dry_run=record['sample'][0],
                                 jobs=record['sample'][1], preference_ok=int(record['visible']),
                                 numeric_ok=int(record['extra']), other_controls_unchanged=1,
                                 tests=record['tests'], raw_failures='|'.join(record['failed']),
                                 unexpected='|'.join(record['unexpected'])))
    with (out/'isolate.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print((out/'isolate.csv').read_text())


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, default=HERE/'reproduction')
    study(p.parse_args().out)
