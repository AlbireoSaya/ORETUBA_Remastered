"""Offline checks of the title candidate. No game, renderer, save files or profile writes."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import math
import os
from pathlib import Path
import re
import struct
import sys
from types import SimpleNamespace as Box


F = Path(__file__).resolve().parent
P = F / "project"
M = P / "motion" / "title"
I = Path("临时/Wingless-FullMotion-20261219/formal")
S = Path("工程/我们没有翅膀——格雷塔迦露德与柳木原/UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01/project")
U = S.parent / "全量制作/speech/project"
BASE = I / "base"
B = BASE / "project"
expected_pck = "ca3d7d5b1466e8d70f179641ac23208af5a32fd5b2a3215b4088bc0069722dc0"
shared_hash = "abe7000851277832ce1e5d8577ee27c527db216c44d1d93bf3f615ffd4458216"


def read(path):
    return path.read_text(encoding="utf-8-sig")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def constant(text, name):
    m = re.search(r"(?m)^const "+name+r"\s*:=\s*",text)
    assert m, name
    value, _ = json.JSONDecoder().raw_decode(re.sub(r",\s*([}\]])",r"\1",text[m.end():]))
    return value


def source_checks():
    import gdtoolkit.parser
    files = sorted(p for p in P.rglob("*") if p.is_file())
    listed = read(F / "production.txt").splitlines()
    assert len(set(listed)) == len(listed)
    assert set(listed)=={p.relative_to(P).as_posix() for p in files}
    assert not [p for p in files if p.suffix not in (".gd",".gdshader",".gdshaderinc")]
    assert sha(BASE / "backup/Wingless.pck")==expected_pck
    members = {m["path"]:m for m in map(json.loads, read(BASE/"members.jsonl").splitlines())}
    assert not (set(listed) & members.keys())
    titles = ["formal/ui/title_panel.gd","formal/ui/title_menu.gd","formal/ui/parasol_audio.gd",
              "formal/title_startup.gd","formal/player.gd","formal/ui/h12.gd","formal/ui/h12_canvas.gd"]
    for key in titles:
        assert sha(B/key)==members[key]["sha256"]
    panel = next(m for m in members.values() if m["path"].endswith("-title_panel.scn"))
    with (BASE/"backup/Wingless.pck").open("rb") as raw:
        raw.seek(panel["offset"])
        scene = raw.read(panel["bytes"])
    assert hashlib.sha256(scene).hexdigest()==panel["sha256"]
    assert all(k+b"\0" in scene for k in [b"Title",b"Backdrop",b"Shade",b"Card",b"Artwork"])
    menu = read(B/"formal/ui/title_menu.gd")
    for token in ['"TwinCity"', '"Mist"', '"Brand"', '"Quest"', '"Art"', '"Version"', '"StartRing"',
                  '"ContinueRing"', '"Products"', 'H.rect(products,47,77,369,255)', 'H.rect($Menu,23,385',
                  'H.rect(ring,430,398+', 'H.rect($Status,207,984', 'Rect2(0,984,208,96)', 'func has_pressed_button()']:
        assert token in menu,token
    checked = json.loads(read(F/"sources.json"))
    for key,record in checked.items():
        assert sha(P/key)==record["sha256"],key
        assert sha(Path(record["source"]))==record["source_sha256"],key
    assert sha(P/"routes/eyes/skin.gdshaderinc")==shared_hash
    scripts=shaders=references=0
    for file in files:
        content=read(file)
        if file.suffix==".gd":
            gdtoolkit.parser.parser.parse(content)
            scripts+=1
            code=re.sub(r"(?m)#.*","",content)
            for bad in [r"\b(KEY_\w+|InputEvent\w*|FileAccess|DirAccess|Audio\w+|OS|DisplayServer|InputMap)\b",
                        r"\b(_input|_unhandled_key_input|probe_pose|probe_state|trigger|action|probe_keys)\b",
                        r'(?:pre)?load\("res://art/', r'res://(?:main|overlay|actor|menu|stage|motion\.gd)', r'UPDATE_ALWAYS']:
                assert not re.search(bad,code),(file.name,bad)
        else:
            shaders+=1
            assert content.count("{")==content.count("}"),file
        for target in re.findall(r'(?:preload\(|#include\s+|extends\s+)"([^"]+)"',content):
            references+=1
            if target=="res://motion/bridge.gd":
                assert (F.parent/"bridge/project/motion/bridge.gd").is_file()
            else:
                dest=P/target[6:] if target.startswith("res://") else file.parent/target
                assert dest.is_file(),(file.name,target)
    painter=read(M/"painting.gd")
    for group in ["WINTER","SUMMER","PERSONAL","ENSEMBLE"]:
        for layer in constant(painter,group):
            text=read(M/(layer+".gd"))
            assert "func setup(" in text or layer=="pose/summer_pose"
            assert "func apply_frame(" in text
    assert "frame_post_draw.connect" in painter and "frame_post_draw.disconnect" in painter
    assert "func _blink(" in read(M/"routes/group.gd") and 'p.get("t", 0.0)' in read(M/"routes/group.gd")
    return {"scripts_parsed":scripts,"shaders_or_includes":shaders,"references":references,
            "baseline":expected_pck,"reused_sources":len(checked),"files":len(files),
            "candidate_sha256":hashlib.sha256("".join(k+" "+sha(P/k)+"\n" for k in sorted(listed)).encode()).hexdigest()}


def catalogue():
    script = read(M/"scenes.gd")
    ids = constant(script,"IDS")
    assert ids==constant(read(S/"main.gd"),"SCENE_IDS")
    assert ids==constant(read(F.parent/"endings/project/motion/endings.gd"),"IDS")
    assert len(set(ids))==len(ids)==15
    resource=read(F.parent/"resources/project/motion/resources.gd")
    resource_sets=constant(resource,"GROUPS")
    resource_sets.update({key:[key] for key in constant(resource,"SINGLE")})
    assert resource_sets.keys()==set(ids)
    traces=read(M/"routes/eyes/traces.gd")
    cards=dict(re.findall(r'\n\t"(.+?)": \{(.+?)\n\t\}',traces,re.S))
    assert set(cards)==set(ids[2:-1])
    rows={}
    for id in ids:
        names=resource_sets[id]
        folder="art/" if id.startswith("asu") else "art/routes/"
        if id in cards:
            extras=re.findall(r'"(?:open|laugh|shut)": "(.+?)"',cards[id])
            assert names==[id]+extras,(id,names,extras)
            assert '"'+id+'"' in read(M/"routes/locks/guide.gd")
            assert '"'+id+'"' in read(M/"routes/body/anatomy.gd")
        rows[id]=[]
        for stem in names:
            path=folder+stem+".png"
            with (S/path).open("rb") as raw:
                header=raw.read(24)
            assert header[:8]==b"\x89PNG\r\n\x1a\n"
            size=struct.unpack(">II",header[16:24])
            assert size==((1600,1200) if id=="tl2_bg1" else (1934,1450))
            rows[id].append({"path":"res://"+path,"size":size,"sha256":sha(S/path)})
    assert len({x["path"] for group in rows.values() for x in group})==23
    return rows


def anchors():
    trial=read(M/"routes/eyes/traces.gd")
    result={}
    for key,card in re.findall(r'\n\t"(.+?)": \{(.+?)\n\t\}',trial,re.S):
        x,y,a,b,g=map(float,re.search(r'frame": Vector4\((.+?),(.+?),(.+?),(.+?)\), "angle": (.+?),',card).groups())
        result[key]=[]
        for vec in re.findall(r'(?:iris|lip)": Vector4\((.+?)\)',card):
            u,v=map(float,vec.split(",")[:2])
            result[key].append(((x+(u-a)*math.cos(g)-(v-b)*math.sin(g))*1440/1934,
                                (y+(v-b)*math.cos(g)+(u-a)*math.sin(g))*1080/1450))
    group=read(M/"routes/group.gd")
    locs=re.findall(r'const (?:EYES|MOUTH) := \[(.*?)\]',group,re.S)
    result["tl2_bg1"]=[(.9*float(x),.9*float(y)) for x,y in re.findall(r"Vector2\((\d+), (\d+)\)","".join(locs))]
    assert len(result["tl2_bg1"])==12
    return result


def geometry(rows):
    spec=read(M/"layout.gd")
    right=constant(spec,"RIGHT")
    hands=constant(spec,"HANDS")
    shift,low,k,logo=[constant(spec,key) for key in ("SHIFT","LOW_Y","LOW_SCALE","GROUP_LOGO")]
    assert (shift,low,k,logo)==(960,527,.90,.66)
    assert not (set(right)&set(hands))
    marks=anchors()
    output={}
    for id in ["auto",*rows]:
        split=id in hands or id=="tl2_bg1"
        dx=shift if id in right or id=="tl2_bg1" else 0
        dy=low if split else 385
        factor=k if split else 1
        brand_x=shift if id in right or id in hands else 0
        q=logo if id=="tl2_bg1" else 1
        logo_rect=(brand_x,0,480*q,384*q)
        menu_rect=(dx,dy-15*factor,474*factor,520*factor)
        products=(brand_x+47*q,77*q,369*q,255*q)
        hot=[(dx+23*factor,dy+70*j*factor,415*factor,70*factor) for j in range(7)]
        assert dy+505*factor<984 and 332*q<dy
        for l,t,w,h in [logo_rect,menu_rect,products,*hot]:
            assert l>=0 and t>=0 and l+w<=1440 and t+h<=984
        def contains(rect,x,y):
            l,t,w,h=rect
            return l<=x<l+w and t<=y<t+h
        for x,y in marks.get(id,[]):
            assert not contains(logo_rect,x,y) and not contains(menu_rect,x,y),(id,x,y)
        for j,(l,t,w,h) in enumerate(hot):
            assert sum(contains(a,l+w/2,t+h/2) for a in hot)==1
            if dx:
                assert not any(contains(a,230,420+70*j) for a in hot)
        output[id]={"buttons":hot,"products":products,"checked_face_points":len(marks.get(id,[]))}
    return output


def main():
    out=I/"title"
    assert out.resolve().drive.lower()=="x:"
    out.mkdir(exist_ok=True)
    for key in ("TEMP","TMP","TMPDIR","APPDATA","LOCALAPPDATA","USERPROFILE","XDG_CACHE_HOME"):
        os.environ[key]=str(out.resolve())
    sys.path.insert(0,str((I.parent/"gateway/parser").resolve()))
    from flow_cases import run_controller
    report=source_checks()
    rows=catalogue()
    layout=geometry(rows)
    checks=run_controller(read(P/"motion/title.gd"),read(M/"scenes.gd"),constant,rows)
    report.update({"tool":"offline, no Godot or live renderer", "scenes":len(rows),
                   "texture_paths":sum(len(g) for g in rows.values()),"geometry_layouts":len(layout),
                   "face_points":sum(g["checked_face_points"] for g in layout.values()),"flow_cases":checks})
    for name,obj in [("resources",rows),("layouts",layout),("verified",report)]:
        (out/(name+".json")).write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print(json.dumps(report,ensure_ascii=False))


if __name__=="__main__":
    main()
