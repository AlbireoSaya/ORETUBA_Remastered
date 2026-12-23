"""Run the gate tests in a private Godot data domain with the HF2 session loaded for comparison."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"pack"))
import check_ui
from prepare_hf3 import DONOR, digest, require

def candidates(_):
    # Reuse the signed-off base and its .gd inventory. Do not introduce a
    # second Session into the delivery. The extra name lives in the test only.
    check_ui.baseline()
    project = check_ui.PARENT/"project"
    files = {n:project/n for n,_ in check_ui.walk(project) if n.endswith(".gd")}
    require(digest(files["formal/session.gd"])=="6b8c1fd90a36fb468eefaf1f0614ad1ea95e8a9632b2c3b7b4d70a667d8ce43a","baseline drift")
    files["formal/gate_hf2_testonly.gd"] = files["formal/session.gd"]
    for name in ["formal/session.gd","formal/ot_recall_completion.gd"]:
        files[name] = HERE.parent/"project"/name
    return files, {}

if __name__=="__main__":
    light = check_ui.light
    light.BASE = check_ui.BASE/"project"
    light.T = check_ui.WORK.parent
    light.PROFILE = "Wingless/Candidate-20261212-RC02"
    light.LIVE = DONOR
    light.OWNERS = ("gate",)
    light.changes = candidates
    sys.argv = [sys.argv[0],"gate","--script",str(HERE/"gate_storage_r02.gd")]
    light.main()
