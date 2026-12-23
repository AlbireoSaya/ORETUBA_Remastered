"""Run an isolated source check on the D4 working tree or a specified frozen PCK overlay."""
from prepare_hf2 import BASE, HERE, HF1, WORK, STAGE, FINAL, require
from prepare import walk
import light, sys

overlay = HERE.parent/"project"
def changes(_):
    result = {}
    for root in (HF1.parent/"project", overlay):
        for key,_ in walk(root):
            require(key not in result and not key.startswith(".godot/"), "Duplicate or generated file " + key)
            result[key] = root/key
    return result, {}

if __name__ == "__main__":
    light.BASE = BASE/"project"
    light.PROFILE = "Wingless/Candidate-20261212-RC02"
    light.T = WORK.parent
    light.LIVE = STAGE if STAGE.is_dir() else FINAL
    light.OWNERS = ("hud", "note", "notes", "modal", "confirm", "splash", "tests", "pack",
                    "featherhud", "notefix", "papermodal", "splashd4", "theme", "themed4")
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
        from hf2 import revision, checked
        i = arguments.index("--revision")
        job = revision(arguments[i+1])
        checked(job)
        overlay = job/"frozen"
        del sys.argv[i:i+2]
    require(((WORK/"staged.json").is_file() and light.LIVE.is_dir())
            or not any(x in arguments for x in ("--frames","--script")), "Missing HF2 sidecars")
    for option in arguments:
        if option.startswith("--"):
            require(option.split("=")[0] in {"--check","--script","--frames","--timeout","--help","--revision"},
                    "Only check, script and frame tests are supported")
    light.main()

