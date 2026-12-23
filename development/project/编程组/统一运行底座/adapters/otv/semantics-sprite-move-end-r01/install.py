"""Install the four authored ordinary SpriteMoveEnd waits."""
from pathlib import Path

HERE=Path(__file__).resolve().parent


def install(frontend):
    for helper in ("OtvR04SameSource(", "OtvR04SameTask(", "OtvR04NumericFields("):
        if "function "+helper not in frontend:
            raise ValueError(f"Load the ordinary r04 source scope helpers first: {helper}")
    def replace(before,after):
        nonlocal frontend
        if frontend.count(before)!=1:
            raise ValueError(f"Changed SpriteMoveEnd anchor: {before!r}")
        frontend=frontend.replace(before,after)
    a="function otvSpriteMoveEnd(t)\n{"
    replace(a,a+"\n\tif(OtvMoveEndR01Start(t)) return;")
    a='\tif(w.kind == "inout_act")'
    replace(a,'\tif(w.kind == "sprite_move_end_r01") { OtvMoveEndR01Tick(w); return; }\n'+a)
    a="function otvCancelAll(reason)\n{"
    replace(a,a+'\n\tif(OTV_WAIT !== null && OTV_WAIT.kind == "sprite_move_end_r01") OTV_WAIT = null;')
    return (HERE/"sprite_move_end.tjs").read_text("utf8")+"\n"+frontend
