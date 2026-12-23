"""Use the existing B2 project plus H8 r01 images and the imported Kobato addition."""
from kobato import *

def changes(_):
    project=G7/"project"
    proj={n:project/n for n,_ in walk(project) if n.endswith(".gd")}
    texture(ASSETS/"project")
    for n in [*OLD_IMAGES,IMAGE]:
        folder=(ASSETS if n==IMAGE else OLD_ASSETS)/"project"
        for item in (n,n+".import",ctex(n)):
            proj[item]=folder/item
    proj[SHEET]=SOURCE/SHEET
    return proj,{}

if __name__=="__main__":
    light.BASE=BASE/"project"
    light.PROFILE="Wingless/Candidate-20261212-RC02"
    light.T=WORK.parent
    light.LIVE=BASE/"test-host"
    light.OWNERS=("kobato","pack","tests")
    light.changes=changes
    opts=sys.argv[:sys.argv.index("--")] if "--" in sys.argv else sys.argv[:]
    for arg in opts:
        if arg.startswith("--"):
            require(arg.split("=")[0] in {"--check","--script","--frames","--timeout","--help"},
                    "Only check, script and frame tests are supported")
    light.main()
