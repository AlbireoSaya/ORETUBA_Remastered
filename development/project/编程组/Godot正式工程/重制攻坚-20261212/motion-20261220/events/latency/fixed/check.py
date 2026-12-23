"""Independent C-relative diagnostic. Only an already locked, zero-closure entry may skip all eye shading."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import hashlib
import json
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import profile_event as clock
from profile_event import base, exact, need, sha, read, combined

ROOT=HERE.parent
BASE=ROOT/"project/motion/events"
EARLY=ROOT/"early/project/motion/events.gd"
DATA=base.I/"events/candidate04/project/motion/events"
PINS={
    EARLY:"eb142a195989efee9f0a25243eb3164eefe2da9e7ae90345d85fde29cbde5332",
    BASE/"surface.gd":"b8eabc66eab6b0d6cf4f3da1b0c278d90a076d7503b81e48bb6b8411144670d0",
    BASE/"contract.gd":"aea1d6d3f3b9d49b4694217350bce5c767e6da9ea9ec7a8042c8ad6ec7014b88",
    BASE/"plain.gdshader":"30551d187c9a8ab8e5156b8babd5209b03de50a22fb238f5b3341cffa373e4f5",
    DATA/"links.json":"95de82d480ab507a2e67c5511bed3d3255c58f926617b0a4e3aa5295377b9bc0",
    DATA/"index.json":"93bf0f395611d28b027cae70c137246749937793d2429cb87b2b20d604042d3d",
}
ROLL="2335786e65919617f642feb1eb34f33642678839f985b6b3d849e4c9861c5bbd"


def once(text,old,new):
    need(text.count(old)==1,old)
    return text.replace(old,new)


def specialize():
    for p,digest in PINS.items():
        need(sha(exact(p))==digest,p)
    service=EARLY.read_bytes().decode("utf8")
    surface=(BASE/"surface.gd").read_bytes().decode("utf8")
    contract=(BASE/"contract.gd").read_bytes().decode("utf8")
    need('var card: Dictionary = _items[entry.id].duplicate(false)' in service and
         'else {"closure":0.0}' in service and 'float(state.get("closure",close))' in surface,"closure contract")
    entry='\tcard.rect = entry.rect\n'
    service=once(service,entry,entry+'\tcard.fixed_expression = entry.mode=="breath" and record.state.get("closure",-1.0)==0.0\n')
    surface=once(surface,'\tif count==0 and not paper_roll:\n',
            '\tvar fixed: bool = card.get("fixed_expression",false)==true\n\tif (count==0 or fixed) and not paper_roll:\n')
    surface=once(surface,'\tif count>0 and simple and not paper_roll:\n',
             '\tif count>0 and simple and not fixed and not paper_roll:\n')
    updated=hashlib.sha256(surface.encode("utf8")).hexdigest()
    contract=once(contract,PINS[BASE/"surface.gd"],updated)
    return {"motion/events.gd":service,"motion/events/surface.gd":surface,"motion/events/contract.gd":contract}


def cohort():
    rows=read(DATA/"index.json")["items"]
    links=read(DATA/"links.json")
    seen=defaultdict(dict)
    stats=Counter()
    def select(row,closure):
        item=rows[row["id"]]
        eyes=sum(len(person["eyes"]) for person in item["people"])
        zero=row["mode"]=="breath" and closure==0.
        return (not eyes or zero) and item["sha256"]!=ROLL
    before=json.dumps(rows,sort_keys=True)
    for group in ("story","gallery"):
        for label,row in links[group].items():
            need(row["mode"] in ("motion","breath") and row["id"] in rows,"entry permission")
            selected=select(row,0. if row["mode"]=="breath" else None)
            need(selected==(row["mode"]=="breath"),(group,label))
            eyes=any(person["eyes"] for person in rows[row["id"]]["people"])
            stats[(group,row["mode"])]+=1
            if selected and eyes:
                stats[(group,"additional")]+=1
                need(not select(row,.2) and not select(dict(row,mode="unknown"),0.),"guard failure")
            seen[row["id"]][row["mode"]]=(group,label,row)
    mixed={k:d for k,d in seen.items() if len(d)==2}
    for key,d in mixed.items():
        for order in (("breath","motion","breath"),("motion","breath","motion")):
            for mode in order:
                row=d[mode][2]
                need(select(row,0.)==(mode=="breath"),"prior entry leaked for "+key)
    need(len(mixed)==14 and len(seen)==236 and sum(len(links[g]) for g in ("story","gallery"))==514,"mixed cohort drift")
    need(stats["story","additional"]==40 and stats["gallery","additional"]==20,"affected rows")
    need(before==json.dumps(rows,sort_keys=True) and rows["cg:yy_02"]["sha256"]==ROLL and
         not select({"id":"cg:yy_02","mode":"breath"},0.),"immutable identity / paper exception")
    return {"entries":{"/".join(k):v for k,v in stats.items()},
            "mixed":{k:{mode:case[:2] for mode,case in d.items()} for k,d in sorted(mixed.items())}}


def run():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    args=cli.parse_args()
    clock.authorize()
    result=cohort()
    data=specialize()
    for text in data.values():
        combined.parse_gd(text.encode("utf8"))
    hashes={}
    for name,text in data.items():
        output=HERE/"project"/name
        blob=text.encode("utf8")
        if args.write:
            output.parent.mkdir(parents=True,exist_ok=True)
            exact(output.parent,HERE)
            with output.open("xb") as target:
                target.write(blob)
        need(exact(output,HERE).read_bytes()==blob,name)
        hashes[name]=sha(output)
    manifest=(json.dumps({"schema":"events-fixed-expression/1","base_pck":"cb1be6d8ff8c758a6e9001967af18b36526e8e43c522a99f3d021b75089747b1",
        "diagnostic":True,"verified_by":"offline implementation parity and metadata only","files":hashes,
        **result},sort_keys=True,ensure_ascii=False,indent=2)+"\n").encode("utf8")
    dest=HERE/"manifest.json"
    if args.write:
        with dest.open("xb") as out:
            out.write(manifest)
    need(exact(dest,HERE).read_bytes()==manifest,"manifest")
    print(sha(dest),hashes,result["entries"],len(result["mixed"]))


if __name__=="__main__":
    run()
