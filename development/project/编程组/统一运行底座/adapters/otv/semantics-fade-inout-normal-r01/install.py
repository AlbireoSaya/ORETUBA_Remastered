"""Compose the bounded M/J2 plain-fade implementation without changing a shared profile."""
from hashlib import sha256
from pathlib import Path
import shutil

HERE=Path(__file__).resolve().parent
OTV=HERE.parent
NATIVE=OTV/"otv_visual_semantics_2915_r02.tjs"
NATIVE_SHA="81cb67707c785c31e49b58f13a302db9804e260afb00c07db3df879944b1903f"
MODULE=HERE/"fade_normal.tjs"


def edit(s,anchor,value):
    if s.count(anchor)!=1:
        raise ValueError("Changed OTV plain-fade port: "+anchor)
    return s.replace(anchor,value)


def add(s,anchor,value):
    return edit(s,anchor,anchor+value)


def write(path,source):
    with path.open("x",encoding="utf8",newline="\n") as f:
        f.write(source)


def make_scope(source,selected_scenes):
    sites={}
    for row in source["rows"]:
        if row["kind"] not in ("FadeOut","FadeIn") or row["scene"] not in selected_scenes:
            continue
        item=sites.setdefault(row["scene"],{"sha":row["source_sha256"],"tasks":{}})
        assert item["sha"]==row["source_sha256"]
        fields={k:v if isinstance(v,list) else [v] for k,v in row["params"].items()}
        assert fields["Type"]==[0] and fields["Color"] in ([0,0,0,255],[255]*4)
        item["tasks"][row["task"]]={**{k:row[k] for k in ("kind","node","line")},
                                   "fields":[[k,v] for k,v in fields.items()]}
    if set(sites)!=set(selected_scenes):
        raise ValueError("Scoped fade scene missing")
    return sites


def install(front,run,tjs,source,scenes):
    if sha256(NATIVE.read_bytes()).hexdigest()!=NATIVE_SHA:
        raise ValueError("Reviewed fade controller changed")
    for path in (MODULE,NATIVE):
        with path.open("rb") as src,(run/path.name).open("xb") as out:
            shutil.copyfileobj(src,out)
    write(run/"fade_normal_scope.tjs","var OTV_FADE_NORMAL_SITES="+tjs(make_scope(source,scenes))+";\n")
    front=add(front,'\tOtvUExec("otv_character_geo_bridge.tjs");',
              '\n\tOtvUExec("otv_visual_semantics_2915_r02.tjs");\n\tOtvUExec("fade_normal_scope.tjs");'
              '\n\tOtvUExec("fade_normal.tjs");\n\tOtvFadeNormalInstall();')
    front=edit(front,'\tif(ty == "FadeOut")\n\t{\n\t\totvFadeStart(',
               '\tif(OtvFadeNormalConsume(t)) return;\n\tif(ty == "FadeOut")\n\t{\n\t\totvFadeStart(')
    front=edit(front,'\tif(OTV_FADE !== null && OTV_FADE.active == true)\n\t\totvBlitBlackRectTo(',
               '\tif(!OtvFadeNormalDraw(layer) && OTV_FADE !== null && OTV_FADE.active == true)\n\t\totvBlitBlackRectTo(')
    front=edit(front,'\tif(OTV_FADE !== null && OTV_FADE.active == true) otvFadeTick();',
               '\tif(!OtvFadeNormalTick() && OTV_FADE !== null && OTV_FADE.active == true) otvFadeTick();')
    front=edit(front,'\tif(w.kind == "se_native")\n\t{',
               '\tif(w.kind == "plain_fade_2915") { OtvFadeNormalPoll(w); return; }\n\tif(w.kind == "se_native")\n\t{')
    for fn,args in (("otvCancelAll","reason"),("otvPrepareSceneSwitch",""),("otvLoadScene","index, preserveStage")):
        front=add(front,f"function {fn}({args})\n{{",f'\n\tOtvFadeNormalReset("{fn}");')
    return front
