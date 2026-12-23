"""Install the two corroborated M01 player saves in an opt-in OTV adapter."""
from hashlib import sha256
from pathlib import Path

HERE=Path(__file__).resolve().parent
CORE=HERE.parent/"save-restore-normal-r01/ordinary-slot.tjs"
CORE_SHA="c06cbfa61be25de1486c49682030c7bbdf3001bf49290bd0ebc1e607b4e76868"
PLAYER=HERE/"player_menu.tjs"

def replace(text,old,new):
    if text.count(old)!=1:
        raise ValueError("Changed OTV slot integration anchor: "+old)
    return text.replace(old,new)

def compose(adapter,frontend):
    frozen=CORE.read_bytes()
    if sha256(frozen).hexdigest()!=CORE_SHA:
        raise ValueError("Independently reviewed OTV slot core changed")
    slots=replace(frozen.decode("utf-8-sig"),"OtvSlotInteger(slot,2)","OtvSlotInteger(slot,60)")
    # OTV's audio consumers retain their normal ports. Before a replay
    # releases its active scene, all recognized audio intents remain local.
    frontend=replace(frontend,'if(otvStr(t.voice_res) != "")',
        'if(otvStr(t.voice_res) != "" && (OtvMenuReplay === null || !OtvMenuDeferAudio(t,"voice",otvResourcePath(t.voice_res))))')
    frontend=replace(frontend,'\t\tOTV_BGM_FADE = null;\n\t\tvar bOk = false;',
        '\t\tOTV_BGM_FADE = null;\n\t\tif(OtvMenuReplay !== null && OtvMenuDeferAudio(t,"bgm",otvResourcePath(t.bgm_res))) { otvEndTask(t); return; }\n\t\tvar bOk = false;')
    frontend=replace(frontend,'function otvExecTask(t)\n{',
        'function otvExecTask(t)\n{\n\tif(!OtvMenuAllowTask(t)) { otvFail("OTV_PLAYER_LOAD_UNSUPPORTED_PREFIX"); return; }')
    adapter=replace(adapter,"UHRegisterAdapter(",slots+"\n"+PLAYER.read_text("utf-8-sig")+"\nUHRegisterAdapter(")
    for method,current,replaced in (
        ("start","OtvUnifiedStart","OtvMenuStart"),
        ("input","OtvUnifiedInput","OtvMenuInput"),
        ("poll","OtvUnifiedPoll","OtvMenuPoll"),
    ):
        adapter=replace(adapter,f'"{method}"=>{current}',f'"{method}"=>{replaced}')
    return adapter,frontend
