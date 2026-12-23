"""Compose the SceneJumpDialog control candidate in an isolated prepared frontend."""
from pathlib import Path


def install(frontend):
    def replace(old, new):
        nonlocal frontend
        if frontend.count(old) != 1:
            raise ValueError(f"SceneJumpDialog consumer anchor changed: {old!r}")
        frontend = frontend.replace(old, new)

    replace('if(ty == "SceneJumpDialog") { otvDialogBegin(t); return; }',
            'if(ty == "SceneJumpDialog") { OtvSceneJumpBegin(t); return; }')
    replace('if(ty == "SceneJumpDialogEnd") { otvDialogEnd(t); return; }',
            'if(ty == "SceneJumpDialogEnd") { OtvSceneJumpEnd(t); return; }')
    replace('\tif(w.kind == "choice")\n\t{\n\t\tif(w.choice == 1)',
            '\tif(w.sceneJumpRead === true) { OtvSceneJumpChoose(w); return; }\n'
            '\tif(w.kind == "choice")\n\t{\n\t\tif(w.choice == 1)')
    anchor = 'function otvWaitTick()\n{\n\tvar w = OTV_WAIT;\n\tif(w === null) { OTV_STATE = "running"; return; }'
    replace(anchor, anchor + '\n\tif(w.sceneJumpRead === true) { OtvSceneJumpWaitTick(w); return; }')
    anchor = 'function otvCancelAll(reason)\n{'
    replace(anchor, anchor + '\n\tOtvSceneJumpCancel(OTV_WAIT, reason);')
    for field in ("fromL", "from"):
        anchor = f'var {field} = OTV_SCENE.id;\n'
        tabs = "\t\t" if field == "fromL" else "\t"
        replace(anchor, anchor + tabs + f'OtvSceneJumpMarkSceneRead({field}, "NextScene");\n')
    anchor = 'function otvLoadScene(index, preserveStage)\n{'
    replace(anchor, anchor + '\n\tOTV_SJ_CHOICE = -1;')
    return (Path(__file__).parent / "scene_jump_read.tjs").read_text("utf-8-sig") + "\n" + frontend
