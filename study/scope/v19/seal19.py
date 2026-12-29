"""Verify blind inputs and each isolated output. No pairing map or historical labels needed."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path

V19 = Path(__file__).resolve().parent
LANES = ("alpha","beta")
FIELDS = ["id","match","change","kind","reason"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def rating(path):
    data = load(path)
    assert len(data) == 82 and len({r["id"] for r in data}) == len(data)
    for r in data:
        assert list(r)==FIELDS and r["reason"].strip()
        assert r["match"] in ("clear","weak","lost")
        assert r["match"] != "lost" or r["change"]=="unknown"
        assert r["kind"] in {"yes":{"guard","flow","any","cast","other"},
                             "no":{"same"},"unknown":{"unknown"}}[r["change"]]
    return data


def freeze(root, record):
    manifest = []
    for item in load(V19/"packets.csv"):
        side = item["lane"]
        assert side in LANES
        folder = root / side
        packet = folder/"packet.jsonl"
        assert sha(packet)==item["packet"] and sha(folder/"rubric.md")==item["rubric"]
        codes = [json.loads(line)["id"] for line in packet.read_text(encoding="utf8").splitlines()]
        path = folder/"ratings.csv"
        data = rating(path)
        assert [r["id"] for r in data] == codes
        manifest.append(dict(lane=side,packet=item["packet"],count=len(codes),ratings=sha(path)))
    assert [r["lane"] for r in manifest]==list(LANES)
    for r in manifest:
        side = r["lane"]
        raw = (root/side/"ratings.csv").read_bytes()
        dest = V19/(side+".csv")
        if record and not dest.exists():
            dest.write_bytes(raw)
        assert sha(dest)==r["ratings"]
        print(side,r["count"],r["ratings"])
    output = io.StringIO()
    writer = csv.DictWriter(output,list(manifest[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(manifest)
    target = V19/"seal.csv"
    if record and not target.exists():
        target.write_bytes(output.getvalue().encode())
    assert target.read_bytes()==output.getvalue().encode()


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("packets",type=Path)
    parser.add_argument("--record",action="store_true")
    args = parser.parse_args()
    freeze(args.packets,args.record)
