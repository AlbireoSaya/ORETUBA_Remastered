"""Check compressed texture, repeat import and rebuild from the private r01 backup."""
from kobato import *
import runpy
# release/candidate.py imports release/build.py under its ordinary module name.
# Keep this separate revision's executable in a private namespace.
_build=runpy.run_path(str(HERE/"build.py"))
checked,prepare=_build["checked"],_build["prepare"]
from hf2 import pins
import tempfile

GOOD={"width":1254,"height":1254,"mipmaps":10,"rgba_after_alpha_border_fix":True}
def proof():
    report=checked()
    require(check_backup()==read(BACK/"verified.json"),"Missing rollback")
    sig=pins(G7/"project")
    require(all(v["actual"]==v["expected"] and SHEET not in v["files"] for v in sig.values()),"Changed validator")
    evidence=JOB/"texture-proof"
    (evidence/"project").mkdir(parents=True)
    (evidence/"project/project.godot").write_text('config_version=5\n[application]\nconfig/name="KobatoAudit"\n',encoding="utf-8")
    light.execute(light.EDITOR,evidence,light.isolated(evidence),"test",
                  ["--script",str(HERE/"check_kobato.gd"),"--",str(JOB/PCK),str(SOURCE),str(evidence/"result.json")],120)
    require(read(evidence/"result.json")=={"kobato":GOOD},"Readback mismatch")
    with tempfile.TemporaryDirectory(dir=JOB) as temp:
        folder=Path(temp)
        importer.imports(folder/"fresh")
        require(read(folder/"fresh/textures.json")==read(ASSETS/"textures.json"),"Import changed")
        data,delta=prepare(BACK/PCK,folder/"fresh/project",(JOB/"frozen"/SHEET).read_bytes())
        write_pack(BACK/PCK,{**data,**delta},folder/PCK)
        require(digest(folder/PCK)==report["pck"],"Rebuild mismatch")
    save(JOB/"rebuild.json",{"pck":report["pck"],"delta":digest(JOB/"delta.json"),
                            "textures":digest(ASSETS/"textures.json"),"reimported":1,"unaffected_pins":len(sig),
                            "readback":digest(evidence/"result.json")})
    print("Verified import, readback and reconstruction",report["pck"])

if __name__=="__main__":
    proof()
