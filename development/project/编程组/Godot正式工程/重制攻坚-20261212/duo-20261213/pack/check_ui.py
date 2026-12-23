"""Check current H8 sources in a temporary headless project with the six imported textures."""
from duo_assets import *

def changes(_):
    project=PARENT/"project"
    proj={n:project/n for n,_ in walk(project) if n.endswith(".gd")}
    require(check_imports(ASSETS/"project")==read(ASSETS/"textures.json"),"Texture change")
    for n in IMAGES:
        for item in [n,n+".import",ctex(n)]:
            proj[item]=ASSETS/"project"/item
    if (SOURCE/SHEET).exists():
        proj[SHEET]=SOURCE/SHEET
    return proj,{}

if __name__=="__main__":
    light.BASE=BASE/"project"
    light.PROFILE="Wingless/Candidate-20261212-RC02"
    light.T=WORK.parent
    light.LIVE=BASE/"test-host"
    light.OWNERS=("duo","pack","tests")
    light.changes=changes
    opts=sys.argv[:sys.argv.index("--")] if "--" in sys.argv else sys.argv[:]
    for arg in opts:
        if arg.startswith("--"):
            require(arg.split("=")[0] in {"--check","--script","--frames","--timeout","--help"},
                    "Only check, script and frame tests are supported")
    light.main()
