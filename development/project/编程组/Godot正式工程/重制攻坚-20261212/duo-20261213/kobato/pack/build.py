"""Repack H8 r01 with the Kobato script edit and one compressed texture/remap pair."""
from kobato import *
import re
TOOLS=(HERE/"kobato.py",HERE/"build.py",HERE/"check_ui.py",PREV/"duo_assets.py",PREV/"fixed.py",
       importer.G7.parents[1]/"release/pck.py",light.EDITOR)

def current():
    require({n for n,_ in walk(SOURCE)}=={SHEET,IMAGE},"Unexpected source layer")
    code=(SOURCE/SHEET).read_bytes()
    require("kobato" in code.decode("utf-8") and b"\0" not in code,"Invalid guide")
    return code

def prepare(template,root,code):
    base=pack.recipe()[4].bundle(template,PIN)
    added=texture(root)
    require(len(base)==866 and code!=base[SHEET] and not base.keys()&added.keys(),"Source collision")
    require(sha(base[SHEET])==read(PARENT/"delta.json")["after"][SHEET] and
            sha(base[NOTE])=="384b5522d756c981ec477cacbb1610da87c3b4ca371ef185b370c956b2c8431d" and
            b"Wingless/Candidate-20261212-RC02" in base["project.binary"],"Wrong H8 profile")
    uid=re.search(rb'uid="[^"]+"',added[IMAGE+".import"])[0]
    require(not any(uid in data for k,data in base.items() if k.endswith(".import")),"UID collision")
    return base,{**added,SHEET:code}

def audit(base,delta):
    stamp=digest(JOB/PCK)
    data=pack.recipe()[4].bundle(JOB/PCK,stamp)
    require(len(data)==868 and data=={**base,**delta},"Unexpected resources")
    changes=sorted(n for n in data if base.get(n)!=data[n])
    require(set(changes)=={SHEET,ctex(IMAGE),IMAGE+".import"},"Unexpected changes")
    return {"pck":stamp,"base":PIN,"bytes":(JOB/PCK).stat().st_size,"items":len(data),
            "changed":changes,"added":sorted(data.keys()-base.keys()),"unchanged":len(base)-1,
            "entries":{k:sha(data[k]) for k in ["project.binary","formal/player.gd",SHEET,NOTE]},
            "before":{SHEET:sha(base[SHEET])},"after":{k:sha(data[k]) for k in changes},
            "source":{SHEET:sha(delta[SHEET]),IMAGE:ART_HASH},"textures":digest(ASSETS/"textures.json"),
            "tools":{p.name:digest(p) for p in TOOLS}}

def checked():
    source=(JOB/"frozen"/SHEET).read_bytes()
    require(source==current(),"Guide moved")
    report=audit(*prepare(PARENT/PCK,ASSETS/"project",source))
    require(report==read(JOB/"delta.json"),"Build receipt mismatch")
    return report

if __name__=="__main__":
    require(check_backup()==read(BACK/"verified.json"),"Backup drift")
    base,delta=prepare(PARENT/PCK,ASSETS/"project",current())
    write(JOB/"frozen",{SHEET:delta[SHEET]})
    write_pack(PARENT/PCK,{**base,**delta},JOB/PCK)
    proof=audit(base,delta)
    require(current()==delta[SHEET],"Active guide moved")
    save(JOB/"delta.json",proof)
    print(proof["pck"],proof["bytes"],proof["after"][SHEET])
