"""Check six real compressed textures, reimport and reconstruct independently from rollback."""
from guide_pack import *
from duo_assets import imports
from hf2 import pins
import tempfile

def audit(job):
    proof=job/"texture-proof"
    proof.mkdir()
    root=proof/"project"
    root.mkdir()
    (root/"project.godot").write_text('config_version=5\n[application]\nconfig/name="DuoAudit"\n',encoding="utf-8")
    light.execute(light.EDITOR,proof,light.isolated(proof),"test",
                  ["--script",str(HERE/"check_textures.gd"),"--",str(job/PCK),str(SOURCE),str(proof/"result.json")],120)
    result=read(proof/"result.json")
    require(set(result)==NAMES.keys() and all(v=={"width":1254,"height":1254,"mipmaps":10,
            "rgba_after_alpha_border_fix":True} for v in result.values()),"Texture readback failed")

def rebuild(job):
    report=checked(job)
    require(check_backup()==read(BACK/"verified.json"),"Rollback mismatch")
    sig=pins(PARENT/"project")
    require(all(item["actual"]==item["expected"] and SHEET not in item["files"] for item in sig.values()),
            "Changed validator")
    require(not (job/"rebuild.json").exists(),"Rebuild already recorded")
    with tempfile.TemporaryDirectory(dir=WORK) as temp:
        folder=Path(temp)
        imports(folder/"fresh")
        require(read(folder/"fresh/textures.json")==read(ASSETS/"textures.json"),"Fresh import drift")
        data=pack.recipe()[4].bundle(BACK/PCK,PIN)
        delta=textures(folder/"fresh/project")
        delta[SHEET]=(job/"frozen"/SHEET).read_bytes()
        write_pack(BACK/PCK,{**data,**delta},folder/PCK)
        require(digest(folder/PCK)==report["pck"],"Rebuild drift")
    save(job/"rebuild.json",{"pck":report["pck"],"delta":digest(job/"delta.json"),
                             "textures":digest(ASSETS/"textures.json"),"reimported":6,
                             "importer":digest(light.EDITOR),"unaffected_pins":len(sig)})
    print("Independent reconstruction passed",report["pck"])

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["audit","rebuild"])
    parser.add_argument("revision")
    args=parser.parse_args()
    {"audit":audit,"rebuild":rebuild}[args.action](revision(args.revision))
