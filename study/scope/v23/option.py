"""Post hoc diagnostic control. No output JS, no runtime execution."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build import directory, rows, run_node, sha, write_csv
import json
import re


def run(root):
    assert __debug__
    b = {r['arm']:r for r in rows(root/'build.csv')}
    data=[]
    for arm in ['U','Hnew']:
        cwd=directory(root,arm)
        assert b[arm]['src']==sha((cwd/'src/environment.ts').read_bytes())
        for value in ['true','false']:
            code,text,err=run_node(cwd,[root/'A/node_modules/typescript/lib/tsc.js','-p','.',
                      '--pretty','false','--noEmit','--useUnknownInCatchVariables',value],root,no_emit=True)
            assert not err
            msgs=text.strip().splitlines()
            if value=='true':
                assert msgs==json.loads(b[arm]['diagnostics'])
            codes=re.findall(r'error TS(\d+):',text)
            print(arm,value,code,codes,flush=True)
            data.append(dict(arm=arm,ts='4.5.2',useUnknownInCatchVariables=value,exit=code,
                             diagnostic_count=len(codes),codes='|'.join(codes),messages=json.dumps(msgs)))
    write_csv(root/'option.csv',data)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use without -O')
    run(Path(sys.argv[1]).resolve())
