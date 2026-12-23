"""Check source/import/cache/delivery content for all assets in a captured build."""
from common import STAGE,BASE,PIN,pack,digest,save,require
from hashlib import md5,sha256
from pathlib import Path
import re,json,sys
def audit(job):
    reader=pack.recipe()[4]
    project=job/"project"
    blob=job/"Wingless.pck"
    new=reader.bundle(blob,digest(blob))
    changes=json.loads((job/"inputs.json").read_bytes())["project"]
    items={}
    for n,data in new.items():
        if not n.endswith(".import"):
            continue
        src=n.removesuffix(".import")
        source_file=project/src
        exported=re.findall(r'^path(?:\.\w+)?="res://([^"]+)"',data.decode("utf-8"),re.MULTILINE)
        require(len(exported)==1, f"Unexpected import variant {src}")
        cached=project/exported[0]
        record=cached.with_suffix(".md5").read_text("utf-8")
        a=md5(source_file.read_bytes()).hexdigest()
        b=md5(cached.read_bytes()).hexdigest()
        require(f'source_md5="{a}"' in record and f'dest_md5="{b}"' in record,f"Stale cache {src}")
        require(new[exported[0]]==cached.read_bytes(),f"Different pack {src}")
        items[src]={"source_md5":a,"dest_md5":b,"packed_sha256":sha256(new[exported[0]]).hexdigest(),
                    "path":exported[0],"overlay":src in changes,"baseline":(BASE/src).is_file()}
    changed_media={n for n in changes if Path(n).suffix in {".jpg",".jpeg",".png",".ogg",".wav",".ttf"}}
    require(changed_media<=items.keys(),f"Missing import {changed_media-items.keys()}")
    scenes={n:pack.recipe()[0].verify_resource(pack.recipe()[1],new,n)["path"] for n in changes if n.endswith(".tscn")}
    save(job/"asset-audit.json",{"sha256":digest(blob),"imports":items,"scenes":scenes,
        "player_shader_opacity":b"shader_parameter/background_opacity" in new[pack.recipe()[0].verify_resource(pack.recipe()[1],new,"formal/player.tscn")["path"]]})
    print("Checked",len(items),"assets including",len(changed_media),"changes; scenes",list(scenes))
if __name__=="__main__":
    require(re.fullmatch("joint-[a-z0-9-]+",sys.argv[1]),"Bad revision")
    audit(STAGE/sys.argv[1])
