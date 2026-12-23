"""Install the bounded SpriteBS-to-Type5 white-in consumer on the ordinary OTV frontend."""
from pathlib import Path

HERE=Path(__file__).resolve().parent

def install(frontend):
    if "function OtvVisual2915F32(" not in frontend or "function OtvSourceTrim(" not in frontend:
        raise ValueError("Use the ordinary OTV scene-field frontend")
    def replace(anchor,new):
        nonlocal frontend
        if frontend.count(anchor)!=1:
            raise ValueError(f"Missing or ambiguous Type5 insertion point: {anchor!r}")
        frontend=frontend.replace(anchor,new)
    a='\tvar slotName = "BG" + p;'
    replace(a,'\tif(OtvAct5CanStage(t)) { OtvAct5Stage(slot,t); return; }\n'+a)
    a='\t\tif(OiaStart(t, OTV_STAGE, OTV_INOUT, OTV_PREV, otvRenderTo))'
    replace(a,'\t\tif(OtvAct5Start(t)) return;\n'+a)
    a='\tif(w.kind == "inout_act")'
    replace(a,'\tif(w.kind == "inout_act5_source") { if(OtvAct5Tick()) otvWake(); return; }\n'+a)
    for signature in ('otvCancelAll(reason)', 'otvPrepareSceneSwitch()'):
        a='function '+signature+'\n{'
        replace(a,a+'\n\tOtvAct5Reset();')
    return (HERE/"spritebs_act.tjs").read_text("utf8")+"\n"+frontend
