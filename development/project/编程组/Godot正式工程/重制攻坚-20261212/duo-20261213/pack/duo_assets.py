"""Import only six H8 PNGs in a disposable, isolated Godot project."""
from pathlib import Path
from hashlib import md5
import re, sys
HERE=Path(__file__).resolve().parent
G7=HERE.parents[1]/"hud-20261213/pack"
sys.path.insert(0,str(G7))
import hf5,light
from hf5 import pack,write,write_pack,sha,digest,require,read,save,walk,NOTE,PCK
from hf2 import heavy
from prepare_hf3 import T,BASE,plain,stream_copy
PARENT=T/"G7/pack/r02"
PIN="62a2bccd7876c519238cbe3d1d0813b9133cb082d5c1e4c3e8dcd25af63f6f71"
WORK=T/"H8/pack"
ASSETS=WORK/"assets"
SOURCE=HERE.parent/"project"
SHEET="flowchart/flow_sheets.gd"
ROOT="flowchart/art/guide_duos/"
NAMES={"asuka":"羽田鹰志与渡来明日香-共用围巾-r03.png","kyo":"羽田鹰志与山科京-整理领带-r04-脸颊修正.png",
       "misaki":"羽田鹰志与林田美咲-背靠背-r02.png","hiyoko":"千岁鹫介与玉泉日和子-亚历山大说教-r01.png",
       "naru":"成田隼人与凤鸣-骑慢一点-r02.png","ai":"成田隼人与香田亚衣-网吧背后拥抱-r04-隼人脸型精修.png"}
IMAGES={ROOT+k+".png":v for k,v in NAMES.items()}
def ctex(n):
    return ".godot/imported/"+Path(n).name+"-"+md5(("res://"+n).encode()).hexdigest()+".ctex"

def seed(n):
    old="flowchart/art/guide_faces/asuka.png"
    sample=(BASE/"project"/(old+".import")).read_text("utf-8")
    uid="a"+"".join(chr(97+v%25) for v in bytes.fromhex(sha(n.encode()))[:11])
    return re.sub('uid="uid://[^"]+"','uid="uid://'+uid+'"',sample).replace(ctex(old),ctex(n)).replace(
           old,n).replace("mipmaps/generate=false","mipmaps/generate=true").replace(
           "detect_3d/compress_to=1","detect_3d/compress_to=0")

def imports(folder):
    root=folder/"project"
    root.mkdir(parents=True)
    (root/"project.godot").write_text('config_version=5\n[application]\nconfig/name="H8Import"\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n',encoding="utf-8")
    for n,src in IMAGES.items():
        require(stream_copy(SOURCE/n,root/n)==digest(T/"攻略轮盘双人贴纸"/src),"Source mismatch "+n)
        (root/(n+".import")).write_text(seed(n),encoding="utf-8",newline="\n")
    with heavy():
        light.execute(light.EDITOR,folder,light.isolated(folder),"import",["--editor","--import"],150)
    proof=check_imports(root)
    save(folder/"textures.json",proof)
    print("Imported",len(proof),"textures")

def check_imports(root):
    proof={}
    for n,src in IMAGES.items():
        image=(root/n).read_bytes()
        imp=root/(n+".import")
        settings=imp.read_text("utf-8")
        out=ctex(n)
        tex=(root/out).read_bytes()
        record=(root/out).with_suffix(".md5").read_text("utf-8")
        require(sha(image)==digest(SOURCE/n)==digest(T/"攻略轮盘双人贴纸"/src),"Image changed "+n)
        require('source_md5="'+md5(image).hexdigest()+'"' in record and
                'dest_md5="'+md5(tex).hexdigest()+'"' in record,"Stale import "+n)
        expected=['path="res://'+out+'"','source_file="res://'+n+'"',"compress/mode=0",
                  "mipmaps/generate=true","mipmaps/limit=-1","process/size_limit=0",
                  "process/premult_alpha=false",'"vram_texture": false']
        require(all(line in settings.splitlines() for line in expected),"Wrong import settings "+n)
        proof[n]={"source":src,"sha256":sha(image),"import":digest(imp),"path":out,"ctex":sha(tex)}
    return proof

if __name__=="__main__":
    imports(ASSETS)
