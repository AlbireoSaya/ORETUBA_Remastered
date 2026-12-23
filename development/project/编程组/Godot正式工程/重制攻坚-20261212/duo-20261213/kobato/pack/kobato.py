"""H8 r02 uses only the approved paper-plane sticker and the active H8 r01 baseline."""
from pathlib import Path
import sys, argparse
HERE=Path(__file__).resolve().parent
PREV=HERE.parents[1]/"pack"
sys.path.insert(0,str(PREV))
import duo_assets as importer
from fixed import (PCK,EXE,CMD,DOC,ENTRY,DEST,SHEET,WORK,T,BASE,ROOT,NOTE,ctex,stream_copy,
                   fixed,require,plain,read,save,walk,write,write_pack,digest,sha,pack,light)
from duo_assets import ASSETS as OLD_ASSETS, IMAGES as OLD_IMAGES, PARENT as G7
SOURCE=HERE.parent/"project"
PARENT=WORK/"r01"
JOB=WORK/"r02"
ASSETS=JOB/"assets"
BACK=JOB/"rollback"
PIN="a15cfeb98c0e37c3d92e0d7ba00d38eca3a0b2aaa5252080d53007d7db68506a"
PLAN="5c9a044e0f2cb5aabb3131e4567793761f450d060cc1370138b98b7d3dfd4709"
POST="37717e586722bef88cbb521de1d50e1cf5298404388caabf1b8b667a0a756590"
IMAGE=ROOT+"kobato.png"
ART="羽田小鹰志与羽田小鸠-纸飞机-r04-人物与纸飞机精修.png"
ART_HASH="d86b9c47ff158710b0164e238290737d1a944b20ba291fbf560562cdc5b94383"
# Reuse the original isolated importer for just this one path.
importer.SOURCE=SOURCE
importer.IMAGES={IMAGE:ART}

def baseline():
    require(digest(PARENT/"postcheck.json")==POST and digest(PARENT/"install-plan.json")==PLAN,"Wrong H8 base")
    post=read(PARENT/"postcheck.json")
    old=read(PARENT/"install-plan.json")["after"]
    require(post["plan"]==PLAN and post["critical"]==old and old[PCK]==PIN and
            post["entry"]==str(ENTRY) and post["physical"]==str(DEST),"Prior inventory drift")
    return old

def check_backup():
    plain(BACK,True)
    plain(BACK/PCK,unique=True)
    require((BACK/PCK).resolve(strict=True)==BACK/PCK and digest(BACK/PCK)==PIN
            and not (BACK/PCK).samefile(DEST/PCK) and not (BACK/PCK).samefile(PARENT/PCK),"Wrong rollback")
    return {"entry":str(ENTRY),"physical":str(DEST),"plan":PLAN,"sha256":PIN,
            "path":str(BACK/PCK),"bytes":(BACK/PCK).stat().st_size,"unique":True}

def backup():
    require(fixed(PIN)==baseline() and digest(PARENT/PCK)==PIN,"H8 r01 has moved")
    BACK.mkdir()
    require(stream_copy(DEST/PCK,BACK/PCK)==PIN,"Wrong prior package")
    data=check_backup()
    save(BACK/"verified.json",data)
    print(data)

def image():
    require(digest(SOURCE/IMAGE)==ART_HASH==digest(T/"攻略轮盘双人贴纸"/ART),"Wrong selected sticker")

def texture(root):
    image()
    require(importer.check_imports(root)==read(ASSETS/"textures.json"),"Import changed")
    raw=(root/(IMAGE+".import")).read_bytes()
    require(raw.count(b"[deps]")==1,"Wrong remap")
    return {IMAGE+".import":raw.split(b"[deps]")[0].rstrip()+b"\n\x00",ctex(IMAGE):(root/ctex(IMAGE)).read_bytes()}

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action",choices=("backup","import"))
    if cli.parse_args().action=="backup":
        backup()
    else:
        image()
        importer.imports(ASSETS)
