"""Isolated G7 headless test with B2 resources, E5 scripts and the F6 seven-second note."""
from pathlib import Path
import sys, re
HERE=Path(__file__).resolve().parent
F6=HERE.parents[1]/"note7-20261213/pack"
sys.path.insert(0,str(F6))
import hf4
from hf4 import T, require, walk, digest, read, PCK, NOTE
from prepare_hf3 import BASE
import light
WORK=T/"G7/pack"
OVERLAY=HERE.parent/"project"
PIN="3360d50adfaca7a5819cd0d306b1bcde2567518af0dd36c74b08271439cc524a"
def revision(name):
    require(re.fullmatch(r"r[0-9]{2,3}",name),"Invalid revision")
    return WORK/name

def changes(_):
    roots=(hf4.BASE/"project",hf4.SOURCE,OVERLAY)
    result={n:roots[0]/n for n,_ in walk(roots[0]) if n.endswith(".gd")}
    require(digest(roots[1]/NOTE)=="384b5522d756c981ec477cacbb1610da87c3b4ca371ef185b370c956b2c8431d","Wrong F6 note")
    result[NOTE]=roots[1]/NOTE
    for key,_ in walk(OVERLAY):
        require(key.endswith(".gd") and not key.startswith(".godot/") and key!=NOTE,"Unexpected test input")
        result[key]=OVERLAY/key
    return result,{}

if __name__=="__main__":
    light.BASE=BASE/"project"
    light.PROFILE="Wingless/Candidate-20261212-RC02"
    light.T=WORK.parent
    light.LIVE=BASE/"test-host"
    light.OWNERS=("stickers","hud","pack","tests","featherhud","tapenote","feathertest")
    light.changes=changes
    opts=sys.argv[:sys.argv.index("--")] if "--" in sys.argv else sys.argv[:]
    if "--verbose" in opts:
        execute=light.execute
        def verbose(engine,folder,env,label,args,timeout):
            execute(engine,folder,env,label,["--verbose",*args],timeout)
        light.execute=verbose
        sys.argv.remove("--verbose")
        opts.remove("--verbose")
    if "--revision" in opts:
        i=opts.index("--revision")
        job=revision(opts[i+1])
        OVERLAY=job/"frozen"
        data=read(job/"delta.json")
        require(data["base"]==PIN and digest(job/PCK)==data["pck"] and
                {n:digest(OVERLAY/n) for n,_ in walk(OVERLAY)}==data["after"],"Wrong frozen build")
        del sys.argv[i:i+2]
    for arg in opts:
        if arg.startswith("--"):
            require(arg.split("=")[0] in {"--check","--script","--frames","--timeout","--help","--revision"},
                    "Only check, script and frame tests are supported")
    light.main()
