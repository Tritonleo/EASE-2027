"""Validate review form and lock inputs and outputs before decoding answers."""
import csv
import hashlib
from datetime import datetime,timezone
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pack import SEEDS,V,render,manifest,packet

HEADERS={1:'item,policy,strength,result,reason,missing',
         2:'item,compile,outcome,control,merge,behavior,reason,better'}
CHOICES={
    'policy':'reject fulfill either open',
    'strength':'required preferred open',
    'compile':'yes no open',
    'outcome':'reject error_value empty_value other na open',
    'control':'credible weak unfit open',
    'merge':'accept revise avoid open',
    'behavior':'keep change open na'
}


def read(path):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))


def write(path,rows):
    with path.open('x',encoding='utf8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_form(person,n,source):
    form=read(source)
    expected=[x['item'] for x in manifest() if x['reader']==person and x['phase']==n]
    assert [x['item'] for x in form]==expected,(person,n,'order')
    for row in form:
        assert list(row)==HEADERS[n].split(','),(person,row.get('item'),'header')
        for key,value in row.items():
            assert value and value.strip()==value,(person,row['item'],key)
            if key in CHOICES:
                assert value in CHOICES[key].split(),(person,row['item'],key)
    return len(expected)


def verify(n):
    stamp=read(V/f'seal{n}.csv')
    assert len(stamp)==len(SEEDS)
    for person,r in zip(SEEDS,stamp):
        assert r['reader']==person and int(r['phase'])==n
        assert digest(V/'protocol.md')==r['protocol']
        assert hashlib.sha256(render(person,n).encode()).hexdigest()==r['packet']
        src=V/f'{person}-out{n}.csv'
        assert digest(src)==r['response']
        assert check_form(person,n,src)==int(r['items'])
    return stamp


def freeze(folder,n):
    if n==2:
        verify(1)
    rows=[]
    assert not (V/f'seal{n}.csv').exists()
    for person in SEEDS:
        src=folder/f'{person}-out{n}.csv'
        prompt=folder/f'{person}-input{n}.txt'
        assert prompt.read_bytes()==render(person,n).encode()
        count=check_form(person,n,src)
        rows.append(dict(reader=person,phase=n,items=count,protocol=digest(V/'protocol.md'),
                    packet=digest(prompt),response=digest(src),locked_utc=datetime.now(timezone.utc).isoformat()))
    for person in SEEDS:
        name=f'{person}-out{n}.csv'
        with (V/name).open('xb') as dest:
            dest.write((folder/name).read_bytes())
    write(V/f'seal{n}.csv',rows)
    verify(n)
    print('sealed',n,[(r['reader'],r['items'],r['response'][:10]) for r in rows])
    if n==1:
        packet(folder,2)
    else:
        write(V/'key.csv',manifest())


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Use without -O')
    freeze(Path(sys.argv[1]),int(sys.argv[2]))
