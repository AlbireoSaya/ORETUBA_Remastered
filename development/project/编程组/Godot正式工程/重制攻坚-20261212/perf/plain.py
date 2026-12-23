"""Uninstrumented control. Dummy and log routing only, no game options."""
from pathlib import Path
import json,sys,re,time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"release"))
from windows import run,require,digest,STAGE,plain
tag=sys.argv[1]
if len(sys.argv)==4:
    require(re.fullmatch(r"candidate-[a-z0-9-]+",tag),"Invalid release id")
    game=Path(sys.argv[2]).resolve()
    require(game.is_relative_to(Path(r"E:\Wingless-20261212")),"Unexpected candidate location")
    expected=sys.argv[3].lower()
else:
    require(re.fullmatch(r"joint-[a-z0-9-]+",tag),"Invalid release id")
    game=STAGE/tag/"test-host"
    expected=json.loads((game.parent/"verified.json").read_bytes())["sha256"]
plain(game,True)
require(not (game/"override.cfg").exists(),"Uninstrumented host required")
require(digest(game/"Wingless.pck")==expected,"Unexpected PCK")
out=STAGE.parent/"perf"/("plain-"+tag)
if len(sys.argv)==3:
    require(re.fullmatch(r"[a-z0-9-]+",sys.argv[2]),"Invalid attempt")
    out=out.with_name(out.name+"-"+sys.argv[2])
require(run(game,out,"plain","1280x960",25,plain_close=6),"Plain control failed")
require(not (game/"override.cfg").exists(),"Host changed during control")
