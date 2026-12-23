"""Re-export the restored archive with Godot and compare every PCK member."""
from common import HERE,pack,save,require,digest,heavy
from b2_build import job_for,read,NEW
from light import EDITOR
from hashlib import sha256
import subprocess,sys

def main():
    job=job_for(sys.argv[1])
    sources=HERE/"Wingless-source-RC02.pyz"
    prior=read(job/"source-proof.json")
    require(digest(sources)==prior["sha256"],"Archive changed")
    output=job/"reexported.pck"
    with heavy():
        subprocess.run([sys.executable,"-B","-X","utf8",str(sources),"export",str(job/"restored"),
            "--godot",str(EDITOR),"--output",str(output)],check=True,timeout=510,creationflags=subprocess.CREATE_NO_WINDOW)
    result=read(job/"verified.json")
    cfg,builder,_,_,reader=pack.recipe()
    new=reader.bundle(output,digest(output))
    saved=reader.bundle(NEW/"Wingless.pck",result["sha256"])
    require(set(new)==set(saved),"Archive export member set changed")
    changes={k:sha256(v).hexdigest() for k,v in new.items() if v!=saved[k]}
    known={}
    for name in sorted(k[:-6] for k in new if k.endswith(".tscn.remap")):
        dest=cfg.verify_resource(builder,new,name)["path"]
        require(dest==cfg.verify_resource(builder,saved,name)["path"],"Different resource target")
        known[dest]=name
    save(job/"rebuild-report.json",{"archive":prior["sha256"],"candidate":result["sha256"],"reexported":digest(output),
        "entries":len(new),"differences":changes,"scene_outputs":known,"same_except_compiled_scenes":set(changes)<=known.keys()})
    require(set(changes)<=known.keys(),f"Inspect changed resources: {sorted(set(changes)-known.keys())[:12]}")
    print("Rebuilt",len(new),"members, differences in",len(changes),"compiled scenes only")

if __name__=="__main__":
    main()
