"""Read-only OTA gallery consistency tests. No engine, game state or media."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
from build import ROOT, HERE, Q, LINKS, SOB, PINS, rows, sha, check, build

def bitsets(entry):
    if entry["kind"]=="cg":
        flags=[rec["gate_flag"] for rec in entry["variants"]]
    elif entry["kind"]=="portrait_on_background":
        flags=[26]
    else:
        flags=[]
    for m in range(1<<len(flags)):
        yield {f:int(bool(m & (1<<i))) for i,f in enumerate(flags)}

class Expressions:
    """Evaluate only the name table expressions in the recorded slot spans.

    The decoded export in build.py is not used here. Local references are
    followed from the six relocation lists. Calls stop at their argument
    boundary. No external access, rendering, save writes or native functions.
    """
    def __init__(self):
        raw=(ROOT/SOB).read_bytes()
        check(sha(raw)==PINS[SOB],"wrong gallery")
        at=8
        self.globals={}
        self.local={}
        for group in range(6):
            count=struct.unpack_from("<I",raw,at)[0]
            at+=4
            for _ in range(count):
                off,val=struct.unpack_from("<II",raw,at)
                if group==0:
                    self.globals[off]=val
                if group==4:
                    self.local[off]=val
                at+=8
        self.data=raw[at+8:]
        self.code=struct.unpack_from("<I",raw,at)[0]

    def string(self,p):
        check(self.code<=p<len(self.data),"literal pointer",p)
        return self.data[p:self.data.index(b"\0",p)].decode("ascii").lower()

    def case(self,entry,values):
        pc=entry["slot_start_pc"]
        end=entry["slot_end_pc"]
        pos=entry["slot"]-1
        frame={20:pos}
        args=[]
        calls=[]
        cells={}
        def get(p):
            if p in cells:
                return cells[p]
            if p in self.local:
                return self.local[p]
            return struct.unpack_from("<I",self.data,p)[0]
        def put(p,value):
            check(pc<p<end or p in (133619+4*pos,133667+4*pos)
                  or 133715+60*pos<=p<133715+60*(pos+1),"write outside slot",pc,p)
            cells[p]=value
        while pc<end:
            op=get(pc)
            a,b,c=(get(pc+d) for d in (4,8,12))
            if op==30:
                check(pc<b<=end,"guard span",pc,b)
                pc=b if not a else pc+12
            elif op==32:
                put(b,values[self.globals[pc+4]] if pc+4 in self.globals else cells[a])
                pc+=12
            elif op==31:
                put(b,a)
                pc+=12
            elif op==26:
                put(a,cells[a]+1)
                pc+=8
            elif op==35:
                put(b,frame[a-4*len(args)])
                pc+=12
            elif op==34:
                frame[b-4*len(args)]=a
                pc+=12
            elif op in (13,15,20):
                put(c,{13:a+b,15:a*b,20:a|b}[op])
                pc+=16
            elif op==8:
                args.append(a)
                pc+=8
            elif op==4:
                calls.append((pc,a,list(args)))
                pc+=8
            elif op==12:
                check(a==4*len(args),"stack size",pc)
                args.clear()
                pc+=8
            elif op==3:
                pc+=8
            else:
                raise ValueError(("unexpected slot instruction",pc,op))
        check(not args and pc==end,"unbalanced span",pc)
        expected=entry["variants"]
        if entry["kind"]=="cg":
            expected=[v for v in expected if values[v["gate_flag"]]]
        if entry["kind"]=="portrait_on_background" and not values[26]:
            expected=[]
        count=cells.get(133667+4*pos,0)
        check(len(expected)==count and len(calls)==int(count>0),"conditional layout",pc,values)
        if not count:
            check(not any(k>=self.code for k in cells),"inaccessible data written",pc)
            return []
        site,helper,pushed=calls[0]
        check(site==entry["thumb_pc"] and helper==entry["thumb_helper"] and pushed[0]==pos,
              "wrong button",site)
        check(pushed[2:]==([count,len(entry["variants"])] if helper==10720 else []),"variant parameters",site)
        thumb="ota:sys.lpk:"+self.string(pushed[1])+".elg"
        check(thumb==entry["thumb_key"],"thumbnail",site)
        base=cells.get(133619+4*pos)
        actual_base=("ota:pic.lpk:"+self.string(base)+".elg") if base else None
        check(actual_base==(entry["base"] or {}).get("asset_key"),"overlay base",site)
        bank="chr" if base else "pic"
        chosen=["ota:"+bank+".lpk:"+self.string(cells[133715+60*pos+4*i])+".elg" for i in range(count)]
        check(chosen==[v["asset_key"] for v in expected],"name or order",pc,values)
        return chosen

def semantic_checks():
    controls=json.loads((HERE/"summary.json").read_bytes())["controls"]
    d=[json.loads(x) for x in (HERE/"pages.jsonl").read_bytes().splitlines()]
    keys={v["asset_key"] for v in d}
    slots=[json.loads(x) for x in (HERE/"slots.jsonl").read_bytes().splitlines()]
    kd={o["key"]:o["kind"] for o in rows(Q/"kinds/kinds.jsonl")}
    matched={k:kd[r["key"]] for r in rows(LINKS) for k in r["source_keys"]
             if k.startswith("ota:") and kd[r["key"]]=="cg"}
    check(len(kd)==3542 and len(keys)==len(d)==207 and keys==set(matched),"full CG coverage")
    check(all(not v["preview_ok"] and "people" not in v and "primary" not in v for v in d),"access and cast boundary")
    check(all(v["routes"]==[["asuka"],["hiyoko"],["naru"],["kobato"],[],[]][v["page"]] for v in d),"group labels")
    check(not any(v["page"]>=6 for v in d),"gallery roles")
    check(len({(s["page"],s["subpage"],s["action"]) for s in slots})==len(slots)==157,"duplicate control")
    check([s["sheet"].split(":")[-1] for s in controls]==[f"gl_chr{i}.elg" for i in range(1,7)]
          +["gl_chrbg.elg","gl_scene.elg","gl_movie.elg","gl_music.elg","gl_exit.elg"]
          +[f"gl_page{i}.elg" for i in range(1,9)],"GMP button order")
    check([s["action"] for s in slots if s["page"]==7 and s["subpage"]==2]==[19,20,21,22,23],"replay")
    photo=Expressions()
    count=Counter()
    seen=set()
    for slot in slots:
        if slot["page"]>6:
            continue
        check(slot["xy"]==[265+160*((slot["action"]-19)%3),56+120*((slot["action"]-19)//3)],"slot geometry")
        for flags in bitsets(slot):
            active=photo.case(slot,flags)
            count["masks"]+=1
            count[slot["kind"]]+=1
            count["inactive" if not active else "active"]+=1
            if slot["kind"]=="cg":
                seen.update(active)
                if active and not all(flags.values()):
                    count["partial_variant_masks"]+=1
    check(seen==keys,"conditional masks")
    corrections=[json.loads(x) for x in (HERE/"corrections.jsonl").read_bytes().splitlines()]
    check(Counter((r["subpage"],r["slot"]) for r in corrections)==
          Counter({(1,8):2,(1,9):2,(1,10):2,(2,1):3,**{(2,i):1 for i in range(2,10)}}),"old corrections")
    check(all(d[r["page_row"]-1]["asset_key"]==r["asset_key"] and r["routes"]==[]
              and kd[r["key"]]=="cg" and r["page"]==4 for r in corrections),"cross references")
    return dict(cg_original_keys=len(keys),matching_kinds_keys=len(matched),gmp_buttons=len(controls),
                thumbnail_slots=len(slots),layout_evaluation=dict(count),corrections=len(corrections),
                native_gallery_rendered=False,preview_permissions_added=0)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--write",action="store_true")
    args=ap.parse_args()
    result={}
    for name,raw in build().items():
        check((HERE/name).read_bytes()==raw,"output mismatch",name)
        result[name]=hashlib.sha256(raw).hexdigest()
    metrics=semantic_checks()
    receipt=(json.dumps(dict(version="WINGS-ART-01/original_ota/r01",reproduced=result,
                            verification=metrics),ensure_ascii=False,indent=2)+"\n").encode()
    dest=HERE/"verification.json"
    if args.write and not dest.exists():
        with dest.open("xb") as f:
            f.write(receipt)
    check(receipt==dest.read_bytes(),"receipt mismatch")
    print(json.dumps(metrics,ensure_ascii=False))

if __name__=="__main__":
    main()
