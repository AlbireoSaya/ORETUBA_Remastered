"""Add the reviewed white-in implementation with its precise source scope."""
from hashlib import sha256
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
R02 = HERE.parent / "semantics-spritebs-act-r02"
IMPLEMENTATION = {
    R02 / "install.py": "82a7dd1996fc56f4100c6af25eef3bb5979c9337fbfab66884c40f283f0dd48d",
    R02 / "spritebs_act.tjs": "ed404cc3dda3dbca57e80f73581d5e8f2f61cf272db1f367356d06125c0b522f",
}
ANCHOR = "if(OtvAct5CanStage(t)) { OtvAct5Stage(slot,t); return; }"


def install(frontend):
    for dependency, expected in IMPLEMENTATION.items():
        if sha256(dependency.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Reviewed white-in implementation changed: {dependency}")
    for helper in ("function OtvR04SameTask(", "function OtvR04NumericFields("):
        if frontend.count(helper) != 1:
            raise ValueError(f"Load the ordinary r04 scope helpers first: {helper}")
    spec = importlib.util.spec_from_file_location("otv_act5_reviewed_r02", R02 / "install.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    frontend = module.install(frontend)
    if frontend.count(ANCHOR) != 1:
        raise ValueError("The reviewed white-in SpriteBS anchor changed")
    gate = """if(OTV_INDEX < OTV_RUN.count
        && OtvAct5R03Site(OTV_SCENE,t,OTV_RUN[OTV_INDEX]) && OtvAct5CanStage(t))
    {
        OtvAct5Stage(slot,t);
        return;
    }"""
    return (HERE / "scope_guard.tjs").read_text("utf8") + "\n" + frontend.replace(ANCHOR, gate)
