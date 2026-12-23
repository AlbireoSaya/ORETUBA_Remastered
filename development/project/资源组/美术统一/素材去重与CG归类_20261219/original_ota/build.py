"""WINGS-ART-01 / OTA. Only pre-existing instruction and index data are read."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import sqlite3
import struct
from collections import Counter, defaultdict

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
OUT = HERE.relative_to(ROOT)
Q = OUT.parent
R = Q.parents[1]
W = R.parent
SOB = Path("工程/我们没有翅膀 After Story/语料/原文/gallery.sob")
LOADER = W / "编程组/工具/lucifen_sob_loader.py"
GUIDE = R / "剧本/Godot正式剧本/逐场演出/OTA/各场/gallery.md"
MAPPING = R / "krkr素材库/_命名映射表.tsv"
DB = Path("工具/五源素材索引/asset-index.sqlite3")
LINKS = Q / "links/links.jsonl"
DELTA = Q / "kinds/ota-delta.jsonl"
VISUAL = Q / "visual/visual.jsonl"
TMP = Path("临时/Wingless-Assets-20261219/original_ota")
PINS = {
    SOB:"b92a374c3d64de71152829c33b0593006e7bac87587f992808dbdd955fbeef84",
    LOADER:"d3d5095728c6cc4077ab4e0182fc175e70796252481a4f3a3663c24b13672461",
    MAPPING:"a625ceafa8d84250ef480ac6398bf79179a281c5957280df5d0c6efe79238431",
    LINKS:"06b3828aa1ad11427ac0762f56cc937abf3de2a0bc23927496b034a31df4cef1",
    DELTA:"71c51a5da4d9e6ca8756f2964a9be0cff61a7404a247360d539177b740393956",
}
# Eight distinct slots in the first four tabs, plus two counterexamples
# in each collection. These identify the group only, never an unseen CG.
ANCHORS = {
    0: (("asu62","g","渡来明日香"),("asu68","h","渡来明日香")),
    1: (("hiy62","h","玉泉日和子"),("hiy70","h","玉泉日和子")),
    2: (("nar61","g","凤鸣"),("nar62","g","凤鸣")),
    3: (("kob61","g","羽田小鸠"),("kob68","h","羽田小鸠")),
    4: (("mis64","h","林田美咲"),("ai_61","h","香田亚衣")),
    5: (("e_asu20","h","渡来明日香"),("e_hiy24b","h","玉泉日和子")),
}
NAMES = {"渡来明日香":"asuka","玉泉日和子":"hiyoko","凤鸣":"naru","羽田小鸠":"kobato"}
TYPES = ("个人组","个人组","个人组","个人组","混合事件图与立绘展示","混合事件图","背景","回想","影片与职员表","音乐")

def check(ok, *context):
    if not ok:
        raise ValueError(context)

def sha(buf):
    return hashlib.sha256(buf).hexdigest()

def ref(p, where):
    return f"{p.as_posix()}#{where}"

def rows(p):
    return (json.loads(s) for s in (ROOT/p).read_text("utf-8-sig").splitlines())

def encode(d):
    return (json.dumps(d,ensure_ascii=False,separators=(",",":"),sort_keys=True)+"\n").encode()

def lines(seq):
    return b"".join(map(encode,seq))

def ledger():
    names = {}
    for n,line in enumerate((ROOT/MAPPING).read_text("utf-8-sig").splitlines(),1):
        fields = line.split("\t")
        if fields[0]!="ota" or fields[1] not in {"PIC.LPK","CHR.LPK","SYS.LPK"}:
            continue
        if fields[2].lower().endswith(".png"):
            k="ota:"+fields[1].lower()+":"+fields[2][:-4].lower()+".elg"
            check(k not in names,"duplicate archived member",k)
            names[k]=n
    return names

def original_uses():
    db=sqlite3.connect((ROOT/DB).as_uri()+"?mode=ro&immutable=1",uri=True)
    tabs,thumbs={},{}
    try:
        for uid,raw in db.execute("SELECT use_id,record_json FROM asset_use WHERE source='OTA' AND scene='gallery' ORDER BY use_id"):
            row=json.loads(raw)
            pc=row.get("code_pc")
            if pc is None or not (14360<=pc<105516 or pc==115164):
                continue
            check(row["source_sha256"]==PINS[SOB] and row["site"]=="sob:"+str(pc),"gallery edition",uid)
            if pc==115164:
                v=row.get("relationship") or {}
                if v.get("relationship")!="gmp_state_sheet":
                    continue
                check(v["parent_key"]=="ota:sys.lpk:gl_bg.gmp" and v["row"] not in tabs,"GMP",uid)
                tabs[v["row"]]=dict(action=v["row"],sheet=row["key"],xy=v["anchor"],
                                    cell=[v["cell_width"],v["cell_height"]],gmp_offset=v["offset"],use_id=uid)
            else:
                check(pc not in thumbs and row["role"] in {"system.gallery_scene_thumb","system.gallery_music_thumb"},
                      "duplicate or unexpected thumbnail",pc)
                thumbs[pc]=(row["key"],uid)
    finally:
        db.close()
    check(len(thumbs)==157 and set(tabs)==set(range(19)),"original controls")
    return tabs,thumbs

class Gallery:
    # Same-edition dispatch widths from OTA-3230-system-calls/audit_system.py.
    # op7 counts its relocated target words up to the raw -1 terminator.
    WORDS=(1,1,2,2,2,4,2,0,2,2,2,2,2)+(4,)*9+(3,)*2+(4,)*2+(2,)*4+(3,)*11+(4,)*6

    def __init__(self):
        parse=runpy.run_path(str(ROOT/LOADER))["parse_container"]
        info=parse((ROOT/SOB).read_bytes(),SOB.name)
        self.blob=info["data"][info["header"]:]
        self.ss=info["ss"]
        self.rel={k:(t,v) for t,m in enumerate(info["maps"]) for k,v in m.items()}
        self.switches={}
        self.ins={}
        pc=0
        while pc<self.ss:
            op=self.word(pc)
            check(pc not in self.rel and 0<=op<len(self.WORDS),"invalid command",pc)
            if op==7:
                targets=[]
                p=pc+8
                while p<self.ss and self.word(p)!=0xffffffff:
                    targets.append(self.at(p))
                    p+=4
                check(p<self.ss and p not in self.rel and targets==sorted(set(targets)),"jump table",pc)
                self.switches[pc]=targets
                end=p+4
            else:
                end=pc+4*self.WORDS[op]
            self.ins[pc]=(op,end)
            pc=end
        check((self.ss,pc,len(self.ins),len(self.switches))==(128868,128868,10506,7),"instruction count")
        check(all(dst in self.ins for a in self.switches.values() for dst in a),"bad case label")
        self.summary=self.prove_reader()

    def word(self,off):
        return struct.unpack_from("<I",self.blob,off)[0]

    def at(self,off):
        t,v=self.rel[off]
        check(t==4,"local relocation",off)
        return v

    def literal(self,off):
        p=self.at(off)
        check(p>=self.ss,"expected data",off)
        end=self.blob.index(b"\x00",p)
        check(0<end-p<36 and re.fullmatch(rb"[A-Z0-9_./\\%s]+",self.blob[p:end]),"asset token",off)
        return self.blob[p:end].decode("ascii")

    def vector(self,pc,n):
        return list(struct.unpack_from(f"<{n}i",self.blob,self.at(pc+4)))

    def prove_reader(self):
        for pc,dst in [(115164,8),(123012,12644),(123384,12644),(115964,1096),(116084,1096)]:
            check(self.ins[pc][0]==4 and self.at(pc+4)==dst,"dispatch",pc)
        for pc,op,imm in [(122844,44,0),(122872,42,9),(123204,44,11),(123232,42,18),
                          (123360,14,11),(123428,44,19),(123456,42,30),(123512,14,19),
                          (124908,15,15),(124952,15,4)]:
            check(self.ins[pc][0]==op and self.word(pc+8)==imm,"selector",pc)
        for pc,t in [(117248,723),(122804,707),(14248,439),(105988,439),(125004,67)]:
            check(self.ins[pc][0]==5 and self.rel[pc+4]==(1,t),"handler",pc)
        for pc,p in [(13400,133471),(105748,133471),(14172,133343),(105904,133311),
                     (116860,133559),(116936,133511),(124232,133619),(124656,133667),
                     (124884,133715),(124808,129046)]:
            check(self.at(pc+4)==p,"read table",pc)
        for off,val in [(115144,"SYS/GL_BG.GMP"),(115880,"GL_CHRCR"),(116000,"GL_PGCR"),
                        (9700,"SYS\\%s.ELG"),(10936,"SYS\\%s.ELG"),(12260,"SYS\\GL_BGM%s.ELG"),
                        (124348,"PIC\\%s.ELG"),(129046,"CHR\\%s.ELG"),(129050,"PIC\\%s.ELG")]:
            check(self.literal(off)==val,"path template",off)
        check((self.ins[124220][0],self.word(124224),self.word(124228))==(34,1,36) and
              (self.ins[124528][0],self.word(124532),self.word(124536))==(34,0,36),"foreground archive branch")
        return dict(group_y=self.vector(14172,10),page_x=self.vector(105904,8),
                    subpages=self.vector(13400,10),slot_x=self.vector(116860,12),slot_y=self.vector(116936,12))

    def sections(self):
        roots=self.switches[14308]
        for group,(a,b) in enumerate(zip(roots,roots[1:]+[105516])):
            inner=[p for p in self.switches if a<=p<b]
            check(len(inner)<=1,"unexpected nested cases",group)
            mode=max(0,group-6)
            if mode:
                check(self.ins[a][0]==31 and self.word(a+4)==mode and self.at(a+8)==133607,"mode",a)
            pages=self.switches[inner[0]] if inner else [a]
            check(len(pages)==self.summary["subpages"][group],"page count",group)
            for j,(start,end) in enumerate(zip(pages,pages[1:]+[b])):
                check(self.ins[end-8][0]==6 and self.at(end-4)==(105748 if group==9 else 105516),"page exit",start)
                yield group,j,start,end,inner[0] if inner else None

    def entries(self,tabs,thumbs,archive):
        for group,j,start,end,switch in self.sections():
            section=[p for p in self.ins if start<=p<end-8]
            cuts=[p for p in section if self.ins[p][0]==28]
            check(all(self.word(p+4)==20 for p in cuts),"unexpected slot increment",start)
            # Music passes a direct ordinal to its own helper, with actions 31..38.
            if group==9:
                cuts=[p for p in section if self.ins[p][0]==3][:-1]
            boundaries=[start]+[self.ins[p][1] for p in cuts]
            for n,(a,b) in enumerate(zip(boundaries,cuts+[end-8])):
                ran=[p for p in section if a<=p<b]
                calls=[p for p in ran if self.ins[p][0]==4]
                check(len(calls)==1,"slot call count",a)
                pc=calls[0]
                helper=self.at(pc+4)
                check(helper in (9560,10720,12120),"thumbnail helper",pc)
                names=[p for p in ran if self.ins[p][0]==8 and self.rel.get(p+4,(None,))[0]==4]
                check(len(names)==1 and names[0]<pc,"thumbnail argument",pc)
                stem=self.literal(names[0]+4)
                if group==9:
                    check(helper==12120 and self.word(a+4)==n,"music slot",pc)
                    stem="GL_BGM"+stem
                thumb,uid=thumbs[pc]
                check(thumb=="ota:sys.lpk:"+stem.lower()+".elg","thumbnail mismatch",pc)
                action=n+(31 if group==9 else 19)
                entry=dict(page=group,subpage=j+1,slot=n+1,action=action,button=tabs[group]["sheet"],
                           page_action=11+j if self.summary["subpages"][group]>1 else None,
                           switch_pc=switch,page_start_pc=start,slot_start_pc=a,slot_end_pc=b,
                           thumb_key=thumb,thumb_use_id=uid,thumb_pc=pc,thumb_helper=helper)
                if group!=9:
                    entry["xy"]=[self.summary["slot_x"][n],self.summary["slot_y"][n]]
                flag_tests=[p for p in ran if self.ins[p][0]==32 and self.rel.get(p+4,(None,))[0]==0]
                entry["gate_tests"]=[dict(code_pc=p,flag=self.rel[p+4][1]) for p in flag_tests]
                if group>=7:
                    entry["kind"]=("replay","movie_or_credits","music")[group-7]
                    yield entry
                    continue
                data=[]
                dest=None
                base=None
                for p in ran:
                    if self.ins[p][0]!=31 or (p+4) not in self.rel:
                        continue
                    ptr=self.at(p+4)
                    if ptr in (133619,133715):
                        check(dest is None,"unconsumed table",p)
                        dest=(ptr,p)
                    elif ptr!=133667:
                        check(dest and self.word(p+8)==0 and p+8 not in self.rel,"non-table name",p)
                        rec=dict(code_pc=p,table_pc=dest[1],stem=self.literal(p+4))
                        if dest[0]==133619:
                            check(base is None and not data,"base order",p)
                            base=rec
                        else:
                            data.append(rec)
                        dest=None
                check(data and dest is None and len(data)<=15,"variant table",pc)
                if group==6:
                    role="background"
                    check(not base and not flag_tests,"standalone background",pc)
                elif base:
                    role="portrait_on_background"
                    check(group==4 and len(flag_tests)==1 and self.rel[flag_tests[0]+4]==(0,26),"portrait gate",pc)
                else:
                    role="cg"
                    check(len(flag_tests)==(1 if len(data)==1 else 2*len(data)),"conditional variants",pc)
                    if len(data)>1:
                        check([self.rel[x+4] for x in flag_tests[:len(data)]]==
                              [self.rel[x+4] for x in flag_tests[len(data):]],"outer and inner guards",pc)
                    for rec,f in zip(data,flag_tests[-len(data):]):
                        check(f<rec["code_pc"] and self.ins[f+12][0]==30 and self.at(f+20)>rec["code_pc"],
                              "conditional write",pc)
                        rec["gate_pc"]=f
                        rec["gate_flag"]=self.rel[f+4][1]
                for i,rec in enumerate(data):
                    rec["ordinal"]=i+1
                for rec in data+([base] if base else []):
                    bank="chr" if base and rec is not base else "pic"
                    rec["asset_key"]=f"ota:{bank}.lpk:{rec.pop('stem').lower()}.elg"
                    rec["mapping_line"]=archive[rec["asset_key"]]
                entry.update(kind=role,variants=data,base=base)
                yield entry


def named_groups(slots,links,visual):
    # Key and digest must match in the same edition. Never transfer an identity
    # via a family stem, story visit, or artwork selected from a different port.
    proof={}
    for group,points in ANCHORS.items():
        anchors=[]
        seen=set()
        for stem,kind,who in points:
            target=f"ota:pic.lpk:{stem}.elg"
            slot,rec=slots[target]
            check(slot["page"]==group and slot["thumb_pc"] not in seen,"invalid anchor",target)
            seen.add(slot["thumb_pc"])
            match=[(n,l) for n,l in links[target] if l["key"].startswith(kind+":")
                   and l["source_keys"]==[target] and l.get("selected_source_key",target)==target]
            check(len(match)==1,"anchor linkage",target)
            n,l=match[0]
            v=visual[l["key"]]
            check(v["sha256"]==l["sha256"] and v["kind"]=="cg" and v["age_gate"]==l["age_gate"]=="all_ages"
                  and v["inspection"] in ("original","signed_visual_and_zones") and not v["review"]
                  and who in v["people"] and who in v["primary"],"anchor identity",target)
            anchors.append(dict(asset_key=target,thumb_pc=slot["thumb_pc"],variant_pc=rec["code_pc"],
                                primary_anchor=who,key=l["key"],sha256=v["sha256"],inspection=v["inspection"],
                                evidence=[ref(LINKS,"L"+str(n)),ref(VISUAL,"key="+l["key"])]))
        check(len({r["primary_anchor"] for r in anchors})==(1 if group<4 else 2),"tab identity",group)
        proof[group]=anchors
    return proof

def build():
    for path,pin in PINS.items():
        check(sha((ROOT/path).read_bytes())==pin,"input changed",path)
    gallery=Gallery()
    tabs,thumbs=original_uses()
    entries=list(gallery.entries(tabs,thumbs,ledger()))
    check({s["thumb_pc"] for s in entries}==set(thumbs) and len(entries)==len(thumbs),"all slots")
    guide={}
    for n,line in enumerate((ROOT/GUIDE).read_text("utf-8-sig").splitlines(),1):
        m=re.match(r"\| SOB_CODE (\d+) \|",line)
        if m:
            guide[int(m[1])]=(n,line)
    for e in entries:
        n,txt=guide[e["thumb_pc"]]
        check(e["thumb_key"].split(":")[-1] in txt.lower(),"unmatched prior instruction",n)
        e["guide_line"]=n
    for i in range(10):
        check(tabs[i]["xy"][1]+3==gallery.summary["group_y"][i],"button Y",i)
    for i in range(8):
        check(tabs[i+11]["xy"][0]+16==gallery.summary["page_x"][i],"button X",i)
    slots={r["asset_key"]:(e,r) for e in entries if e["kind"]=="cg" for r in e["variants"]}
    check(len(slots)==207 and [r["gate_flag"] for _,r in slots.values()]==list(range(32,239)),"gallery order")
    groups=Counter(e["kind"] for e in entries)
    check(groups=={"cg":103,"portrait_on_background":15,"background":8,"music":12,"replay":15,
                   "movie_or_credits":4},"role census")
    links=defaultdict(list)
    for n,l in enumerate(rows(LINKS),1):
        for k in l["source_keys"]:
            if k in slots:
                links[k].append((n,l))
    check(set(links)==set(slots),"missing source links")
    visual={v["key"]:v for v in rows(VISUAL)}
    proof=named_groups(slots,links,visual)
    pages=[]
    groups_out=[]
    for g in range(10):
        ee=[e for e in entries if e["page"]==g]
        anchors=proof.get(g,[])
        who=anchors[0]["primary_anchor"] if g<4 else None
        groups_out.append(dict(page=g,kind=TYPES[g],button=tabs[g],subpages=gallery.summary["subpages"][g],
                               group_start_pc=gallery.switches[14308][g],subpage_start=[e["page_start_pc"] for e in ee if e["slot"]==1],
                               references=[ref(SOB,"code_pc=14308"),ref(DB,"asset_use/use_id="+str(tabs[g]["use_id"]))],
                               slot_count=len(ee),cg_variant_count=sum(len(e["variants"]) for e in ee if e["kind"]=="cg"),
                               group_owner=who,anchors=anchors,button_caption=None))
    change_by_key={r["asset_key"]:(i,r) for i,r in enumerate(rows(DELTA),1)}
    changes=[]
    for key,(e,v) in slots.items():
        g=e["page"]
        owner=groups_out[g]["group_owner"]
        direct=[(n,l) for n,l in links[key] if l["key"].startswith("g:")]
        check(len(direct)==1,"direct original",key)
        line,l=direct[0]
        pc=e["thumb_pc"]
        index=entries.index(e)+1
        evidence=[ref(SOB,f"code_pc=14308,{pc},{v['code_pc']},124884,125004"),
                  ref(DB,f"asset_use/use_id={e['thumb_use_id']}"),ref(GUIDE,"L"+str(e["guide_line"])),
                  ref(LINKS,"L"+str(line)),ref(OUT/"groups.jsonl","L"+str(g+1)),
                  ref(OUT/"slots.jsonl","L"+str(index))]
        reason=(f"原鉴赏分组 {g} 的两个独立槽均有{owner}实名依据。仅归入原作个人组，出镜另核。"
                if owner else f"原鉴赏分组 {g} 有多个不同人物的独立槽。保留原页，不指定个人。")
        result=dict(asset_key=key,source="OTA",page=g,subpage=e["subpage"],slot=e["slot"],
                    slot_action=e["action"],page_action=e["page_action"],button=e["button"],
                    thumb_key=e["thumb_key"],thumb_pc=pc,variant_pc=v["code_pc"],
                    variant_ordinal=v["ordinal"],gate_flag=v["gate_flag"],gallery_key=l["key"],
                    group_kind=TYPES[g],group_owner=owner,routes=[NAMES[owner]] if owner else [],
                    via="ota_gallery_sob_gmp_named_slots" if owner else "ota_gallery_sob_gmp_mixed_group",
                    confidence="high",review=False,reason=reason,evidence=evidence,preview_ok=False)
        if key in change_by_key:
            i,d=change_by_key[key]
            support=d["support"]
            check(g==4 and d["key"]==l["key"] and l["old_kind"]==d["old_kind"]=="background"
                  and d["kind"]=="cg" and support["gallery_site"]=="sob:"+str(pc)
                  and support["thumb"]==e["thumb_key"] and support["asset_use"]==e["thumb_use_id"],
                  "correction disagrees",key)
            evidence.append(ref(DELTA,"L"+str(i)))
            changes.append(dict(key=d["key"],asset_key=key,old_kind="background",kind="cg",page=g,
                                subpage=e["subpage"],slot=e["slot"],action=e["action"],thumb_pc=pc,
                                variant_pc=v["code_pc"],gate_flag=v["gate_flag"],page_row=len(pages)+1,
                                correction_row=i,routes=[],preview_ok=False))
        pages.append(result)
    check(len(changes)==len(change_by_key)==17 and len({x["thumb_pc"] for x in changes})==12,"old errors")
    out={"pages.jsonl":lines(pages),"groups.jsonl":lines(groups_out),"slots.jsonl":lines(entries),
         "corrections.jsonl":lines(changes)}
    summary=dict(version="WINGS-ART-01/original_ota/r01",inputs={p.as_posix():h for p,h in PINS.items()},
                 metadata_sources=[ref(DB,"asset_use/OTA/gallery"),ref(VISUAL,"key=groups.jsonl/anchors/key"),
                                   GUIDE.as_posix()],
                 code_bytes=gallery.ss,instructions=len(gallery.ins),switches=gallery.switches,
                 layout=gallery.summary,controls=[tabs[i] for i in sorted(tabs)],slots=groups,
                 subpage_count=sum(gallery.summary["subpages"]),cg_by_group=[x["cg_variant_count"] for x in groups_out],
                 cg_keys=len(pages),personal=sum(bool(p["routes"]) for p in pages),mixed=sum(not p["routes"] for p in pages),
                 portrait_variants=sum(len(x["variants"]) for x in entries if x["kind"]=="portrait_on_background"),
                 standalone_background_variants=sum(len(x["variants"]) for x in entries if x["kind"]=="background"),
                 corrections=len(changes),correction_slots=len({x["thumb_pc"] for x in changes}),
                 correction_all_variants=sum(x["variant_ordinal"]>1 for x in pages if x["asset_key"] in change_by_key),
                 preview_permissions=0,files={p:sha(buf) for p,buf in out.items()})
    out["summary.json"]=(json.dumps(summary,ensure_ascii=False,indent=2)+"\n").encode()
    return out

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--write",action="store_true",help="Create the fixed tables if absent.")
    args=ap.parse_args()
    out=build()
    for name,buf in out.items():
        path=HERE/name
        if args.write and not path.exists():
            with path.open("xb") as f:
                f.write(buf)
        check(path.read_bytes()==buf,"version drift",name)
    print(json.dumps({name:sha(buf) for name,buf in out.items()}))

