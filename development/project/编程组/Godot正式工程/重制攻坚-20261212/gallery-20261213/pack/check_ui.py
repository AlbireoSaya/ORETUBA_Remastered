"""Run an isolated source check on the E5 working tree or a specified frozen PCK overlay."""
from prepare_hf3 import BASE, HERE, PARENT, WORK, STAGE, FINAL, require, baseline
from prepare import walk
import light, sys

overlay = HERE.parent/"project"
def changes(_):
    result = {}
    baseline()
    for root in (PARENT/"project", overlay):
        if root==overlay and not root.exists():
            continue
        for key,_ in walk(root):
            if root != overlay and not key.endswith(".gd"):
                continue
            require(key.endswith(".gd") and not key.startswith(".godot/"), "Unexpected E5 source " + key)
            result[key] = root/key
    return result, {}

if __name__ == "__main__":
    light.BASE = BASE/"project"
    light.PROFILE = "Wingless/Candidate-20261212-RC02"
    light.T = WORK.parent
    light.LIVE = STAGE if STAGE.is_dir() else FINAL
    light.OWNERS = ("sound","rail","cg","theme","audio","flow","paper","redbar","title","gallery","catalog","gate","gate5","pack","tapenote","note","tape","tests","notes","gallerye5","notefix","feathertest")
    light.changes = changes
    arguments = sys.argv[:sys.argv.index("--")] if "--" in sys.argv else sys.argv
    if "--verbose" in arguments:
        base_execute = light.execute
        def verbose(engine,folder,env,label,args,timeout):
            base_execute(engine,folder,env,label,["--verbose",*args],timeout)
        light.execute = verbose
        sys.argv.remove("--verbose")
        arguments = sys.argv[:sys.argv.index("--")] if "--" in sys.argv else sys.argv
    if "--revision" in arguments:
        from hf3 import revision, checked
        i = arguments.index("--revision")
        job = revision(arguments[i+1])
        if job.name in ("r05","r07"):
            from prepare_hf3 import digest, read, PCK
            from hf3 import R05_PCK, R05_DELTA, R07_PCK, R07_DELTA
            pck,delta=(R05_PCK,R05_DELTA) if job.name=="r05" else (R07_PCK,R07_DELTA)
            require(digest(job/PCK)==pck and digest(job/"delta.json")==delta, "Wrong E5 baseline")
            require({k:digest(job/"frozen"/k) for k,_ in walk(job/"frozen")}==read(job/"delta.json")["after"],
                    "Wrong script layer")
        else:
            checked(job)
        overlay = job/"frozen"
        del sys.argv[i:i+2]
    require(((WORK/"staged.json").is_file() and light.LIVE.is_dir())
            or not any(x in arguments for x in ("--frames","--script")), "Missing HF3 sidecars")
    for option in arguments:
        if option.startswith("--"):
            require(option.split("=")[0] in {"--check","--script","--frames","--timeout","--help","--revision"},
                    "Only check, script and frame tests are supported")
    light.main()
