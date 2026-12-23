"""Use the unchanged r10 verifier and atomic publisher with the episode-only encoder."""
from pathlib import Path
import hashlib
import importlib.util
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve()
SOURCE=HERE.parents[2]/"r10/publisher/deliver.py"
if hashlib.sha256(SOURCE.read_bytes()).hexdigest()!="48b7f518a9175eb44494ec8e08cdde5498b25d70ff8a9b69450fc704d298b4ff":
    raise RuntimeError("Unexpected E publisher")
spec=importlib.util.spec_from_file_location("verified_publisher",SOURCE)
base=importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
R05=base.R05=base.R05.with_name("render-r07.py")
SHA=base.SHA="1f74d024296d097e84062b538c80bc58471993215f48b6e0ec49b42f10fc3303"
codec=base.codec=base.pinned(R05,SHA)
named=base.named
checked=base.checked
base.require(codec.E.parent/("批次-"+codec.BATCH)==base.FOLDER,"Unexpected destination")
if __name__=="__main__":
    base.require(len(sys.argv)==3,"Expected take and destination")
    take=Path(sys.argv[1])
    key=take.name.rpartition("-")[0]
    base.require(key in codec.ALLOWED and codec.checked_take(take)==take
                 and [s["id"] for s in named.read(take/"encode.json")["segments"]]==[key],
                 "Not an episode source")
    base.publish(take,Path(sys.argv[2]))

