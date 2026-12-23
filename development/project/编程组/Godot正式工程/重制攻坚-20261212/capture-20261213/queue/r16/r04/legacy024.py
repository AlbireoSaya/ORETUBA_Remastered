"""Suspended pending a separate residual-layer decision. No legacy ticket bypass."""
from policy import require,t,run,checks

HOLDS={
    "common-024":"common-024",
    "common-026":"common-026",
    "common-surge-084-091":"common-091",
    "common-surge-175-177":"common-177",
    "common-surge-175-178":"common-178",
    "common-surge-210-220":"common-220",
}


SHEET=run.BASE/"story-dev/portrait-r04/holds-r01.json"
SHA="37952623f3f61a61e6254da7ada0f1cffd40f18ffa173d056f98ea4257b7cd9e"
DATA=t.document(SHEET,SHA)
require(DATA["pck_sha256"]==checks.PCK and
        {k:r["segments"] for k,r in DATA["holds"].items()}=={k:[v] for k,v in HOLDS.items()},
        "Changed visual hold list")


def check(q):
    for key,segment in HOLDS.items():
        r=q.state["jobs"][key]
        require(not r.get("running") and r.get("recorded") and
                q.input_for_hold(r)["delivers"]==[segment],"Drain interrupted or changed deferred job: "+key)

