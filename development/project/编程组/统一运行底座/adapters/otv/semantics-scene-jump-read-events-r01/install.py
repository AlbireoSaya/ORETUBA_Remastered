"""Add observations for a future save adapter to the frozen SceneJump consumer."""
from pathlib import Path


def install(frontend):
    def replace(old, new):
        nonlocal frontend
        if frontend.count(old) != 1:
            raise ValueError(f"SceneJump event anchor changed: {old!r}")
        frontend = frontend.replace(old, new)

    if "function OtvSceneJumpLatestEvent()" in frontend:
        raise ValueError("SceneJump events already installed")
    anchor = "function otvLoadScene(index, preserveStage)\n{\n\tOTV_SJ_CHOICE = -1;"
    replace(anchor, anchor + "\n\tOtvSceneJumpBeginEventGeneration();")
    anchor = "\t\totvJumpTag(unread, task.id);"
    replace(anchor, anchor + '''
		if(OTV_STATE != "blocked")
			OtvSceneJumpRecordEvent(scene, task.id, task.name, task.line, "automatic", "automatic", unread, -1, "initial_gate");''')
    anchor = "\tOTV_WAIT.sceneJumpRead = true;"
    replace(anchor, anchor + "\n\tOTV_WAIT.sceneJumpTaskName = task.name;")
    anchor = "\totvJumpTag(tag, w.id);"
    replace(anchor, anchor + '''
	if(OTV_STATE != "blocked")
	{
		var automatic = branch == "automatic";
		OtvSceneJumpRecordEvent(w.sc, w.id, w.sceneJumpTaskName, w.line,
			automatic ? "automatic" : "user_confirm", branch, tag,
			automatic ? -1 : OTV_SJ_CHOICE, automatic ? "frame_gate" : "input_confirmed");
	}''')
    anchor = '\tif(w === null || w.sceneJumpRead !== true) return;\n\tOTV_WAIT = null;'
    replace(anchor, anchor + '''
	OtvSceneJumpRecordEvent(w.sc, w.id, w.sceneJumpTaskName, w.line, "cancel", "cancel", "", -1, reason);''')
    return (Path(__file__).parent/"scene_jump_events.tjs").read_text("utf-8-sig") + "\n" + frontend
