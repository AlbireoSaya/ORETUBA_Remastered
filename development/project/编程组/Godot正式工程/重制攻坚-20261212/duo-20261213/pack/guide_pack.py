"""Build and recheck H8 against the unchanged G7 r02 PCK."""
from fixed import *
import argparse

def revision(name):
    require(re.fullmatch("r[0-9]{2,3}",name),"Bad revision")
    return WORK/name

def textures(root):
    require(check_imports(root)==read(ASSETS/"textures.json"),"Texture audit differs")
    added={}
    for n in IMAGES:
        raw=(root/(n+".import")).read_bytes()
        require(raw.count(b"[deps]")==1,"Unknown import record")
        added[n+".import"]=raw.split(b"[deps]")[0].rstrip()+b"\n\x00"
        added[ctex(n)]=(root/ctex(n)).read_bytes()
    return added

def native():
    base=pack.recipe()[4].bundle(PARENT/PCK,PIN)
    require(len(base)==854 and b"Wingless/Candidate-20261212-RC02" in base["project.binary"]
            and sha(base[NOTE])=="384b5522d756c981ec477cacbb1610da87c3b4ca371ef185b370c956b2c8431d",
            "G7 runtime drift")
    example="flowchart/art/guide_faces/asuka.png.import"
    require((BASE/"project"/example).read_bytes().split(b"[deps]")[0].rstrip()+b"\n\x00"==base[example],
            "Unexpected G7 import format")
    return base

def inputs(sheet,root):
    base=native()
    added=textures(root)
    require(len(added)==12 and not base.keys()&added.keys(),"Texture collision")
    def ids(data):
        return [re.search(rb'uid="([^"]+)"',b)[1] for n,b in data.items()
                if n.endswith(".import") and b'uid="' in b]
    require(len(set(ids(added)))==6 and not set(ids(added))&set(ids(base)),"Texture UID collision")
    require(sheet!=base[SHEET] and b"guide_duos" in sheet and b"\x00" not in sheet,"Unexpected guide code")
    sheet.decode("utf-8")
    return base,{SHEET:sheet,**added}

def check(job,base,delta):
    stamp=digest(job/PCK)
    data=pack.recipe()[4].bundle(job/PCK,stamp)
    require(len(data)==866 and data=={**base,**delta},"Pack mismatch")
    changes=sorted(n for n in data if base.get(n)!=data[n])
    require(set(changes)==delta.keys(),"Unexpected changes")
    return {"pck":stamp,"base":PIN,"items":len(data),"bytes":(job/PCK).stat().st_size,
            "entries":{k:sha(data[k]) for k in ["project.binary","formal/player.gd",SHEET,NOTE]},
            "changed":changes,"added":sorted(data.keys()-base.keys()),"unchanged":len(base)-1,
            "before":{SHEET:sha(base[SHEET])},"after":{k:sha(data[k]) for k in changes},
            "source":{k:digest(SOURCE/k) for k in [SHEET,*IMAGES]},
            "textures":digest(ASSETS/"textures.json"),"tools":{p.name:digest(p) for p in
                (HERE/"duo_assets.py",HERE/"guide_pack.py",HERE/"fixed.py",HERE/"check_ui.py",
                 G7.parents[1]/"release/pck.py",light.EDITOR)}}

def current():
    require({n for n,_ in walk(SOURCE)}==set(IMAGES)|{SHEET},"Unexpected source tree")
    return (SOURCE/SHEET).read_bytes()

def checked(job):
    code=(job/"frozen"/SHEET).read_bytes()
    require(code==current(),"Active guide changed")
    report=check(job,*inputs(code,ASSETS/"project"))
    require(read(job/"delta.json")==report,"Build receipt drift")
    return report

def build(job):
    require(check_backup()==read(BACK/"verified.json"),"Backup drift")
    base,delta=inputs(current(),ASSETS/"project")
    job.mkdir()
    write(job/"frozen",{SHEET:delta[SHEET]})
    write_pack(PARENT/PCK,{**base,**delta},job/PCK)
    report=check(job,base,delta)
    require(current()==delta[SHEET],"Working tree moved")
    save(job/"delta.json",report)
    print(report["pck"],report["bytes"],report["after"][SHEET])

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("revision")
    build(revision(cli.parse_args().revision))
