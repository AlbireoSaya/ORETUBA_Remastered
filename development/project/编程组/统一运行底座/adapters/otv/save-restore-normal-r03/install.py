"""Opt-in OTV ordinary player slots with r05 BGM and SceneJump interop."""
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
OTV = HERE.parent
CORE = OTV / "save-restore-normal-r01/ordinary-slot.tjs"
MENU = OTV / "save-restore-normal-r02/player_menu.tjs"
SEMANTICS = HERE / "scene_load.tjs"
PINS = {
    CORE: "c06cbfa61be25de1486c49682030c7bbdf3001bf49290bd0ebc1e607b4e76868",
    MENU: "60db74819b1cd8ac2d962033e6e8d3f59852f4e6758c5b592eae370218059d01",
}


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Changed OTV save-menu integration anchor: " + old)
    return text.replace(old, new)


def reviewed(path):
    data = path.read_bytes()
    if sha256(data).hexdigest() != PINS[path]:
        raise ValueError("Reviewed OTV menu input changed: " + str(path))
    return data.decode("utf-8-sig").replace("\r\n", "\n")


def extend_slot_reader(source):
    source = replace(source, '|| lines[0] != "otv-ordinary-slot/1" || lines[1] != scope.anchor',
                     '|| lines[1] != scope.anchor')
    source = replace(source, '    var steps = [];\n    for(var i = 7;',
                     '''    var format = lines[0], decision = null, first = 8;
    if(format == "otv-ordinary-slot/1")
    {
        var fields = lines[7].split(":");
        if(fields.count == 4 && fields[0] == "choice" && fields[1] == "100"
            && OtvSlotInteger(fields[2],36000) >= 0 && fields[3] == "advance")
            decision = OtvMenuDecision("no_jump","NoJump");
    }
    else if(format == "otv-ordinary-slot/2") decision = OtvMenuReadDecision(lines[7]);
    if(decision === null) return null;
    var steps = [];
    for(var i = first;''')
    source = replace(source, '''        if(fields.count != 4 || (fields[0] != "choice" && fields[0] != "message")
            || (fields[3] != "reveal" && fields[3] != "advance")
            || (fields[0] == "choice" && fields[3] != "advance")) return null;''',
                     '''        if(fields.count != 4 || fields[0] != "message"
            || (fields[3] != "reveal" && fields[3] != "advance")) return null;''')
    return replace(source, "    return %[revision:revision, task:task, age:age, steps:steps];",
                   '''    var result = %[revision:revision, task:task, age:age, steps:steps,
        decision:decision, format:format];
    return OtvMenuValidate(result) ? result : null;''')


def extend_slot_core(source):
    source = extend_slot_reader(source)
    source = replace(source, "OtvSlotInteger(slot,2)", "OtvSlotInteger(slot,60)")
    source = replace(source, "selected:selected, rows:[], cursor:0,",
                     "selected:selected, rows:[], cursor:0, decision:null,")
    choice_test = '    var isChoice = w !== null && w.kind == "choice" && OtvSlotSourceTask() == s.scope.anchorChoice;\n'
    source = replace(source, choice_test, "")
    source = replace(source, "(isChoice || isMessage)", "isMessage")
    source = replace(source, '        if(isChoice && w.choice != 0) { s.enabled = false; return; }\n', "")
    source = replace(source, '    var lines = ["otv-ordinary-slot/1",s.scope.anchor,s.scope.scene,s.scope.sourceSha,'
                     '\n        ""+revision,""+sourceTask,""+(OTV_TICK-s.since)];',
                     '''    var decision = OtvMenuLiveDecision();
    if(!OtvMenuValidDecision(decision)) throw new Exception("OTV_PLAYER_SLOT_BRANCH");
    var lines = ["otv-ordinary-slot/2",s.scope.anchor,s.scope.scene,s.scope.sourceSha,
        ""+revision,""+sourceTask,""+(OTV_TICK-s.since),"branch:"+decision.branch+":"+decision.tag];''')
    source = replace(source, 'if(w.kind != "choice" && w.kind != "message") return false;',
                     'if(w.kind != "message") return false;')
    source = replace(source, '        OtvUnifiedInput(host,%[kind:"keyDown",key:13]);',
                     '        OtvMenuReplayMessage(w,r.action);')
    return replace(source, '    s.selected = null;\n    OtvSlotMarkCurrentMessage();',
                   '    s.selected = null;')


def extend_menu_shell(source):
    start = source.index("function OtvMenuChoices(")
    end = source.index("function OtvMenuPaintChoices(")
    source = source[:start] + SEMANTICS.read_text("utf-8-sig") + "\n" + source[end:]
    source = replace(source, '    OtvUnifiedStart(host,request);\n    OTV_TIMER.enabled=false;',
                     '    OtvUnifiedStart(host,request);\n    OTV_TIMER.enabled=false;\n    OtvMenuBindServices(request);')
    source = replace(source, '        OtvMenuReplay = %[target:selected.task,voice:"",bgm:""];',
                     '        OtvMenuReplay = %[target:selected.task,voice:"",bgmTicket:null];')
    return replace(source, '''        host.services.log("OTV_LOAD_PREFIX_BEGIN",
            "slot="+slot+" target="+selected.task+" scene_visible="+host.stage.visible);
        OTV_TIMER.enabled=true;''',
                   '''        host.services.log("OTV_LOAD_PREFIX_BEGIN",
            "slot="+slot+" target="+selected.task+" scene_visible="+host.stage.visible);
        OtvMenuRestoreBranch(selected);
        OTV_TIMER.enabled=true;''')


def compose(adapter, frontend):
    for dependency in ("OtvR05SetBgmTaskDeferral", "OtvR05BgmRestoreTicket", "OtvR05CommitBgmRestore",
                       "OtvSceneJumpRestoreM01Decision", "OtvSceneJumpLatestEvent"):
        if frontend.count("function " + dependency + "(") != 1:
            raise ValueError("Missing OTV save-menu dependency: " + dependency)
    if frontend.count("if(OtvR05BgmDispatch(t)) return;") != 2:
        raise ValueError("OTV r05 BGM must own both normal dispatch ports")
    frontend = replace(frontend, 'if(otvStr(t.voice_res) != "")',
                       'if(otvStr(t.voice_res) != "" && !OtvMenuDeferVoice(t,otvResourcePath(t.voice_res)))')
    frontend = replace(frontend, 'function otvExecTask(t)\n{',
                       'function otvExecTask(t)\n{\n\tif(!OtvMenuAllowTask(t))'
                       ' { otvFail("OTV_PLAYER_LOAD_UNSUPPORTED_PREFIX"); return; }')
    modules = extend_slot_core(reviewed(CORE)) + "\n" + extend_menu_shell(reviewed(MENU))
    adapter = replace(adapter, "UHRegisterAdapter(", modules + "\nUHRegisterAdapter(")
    for method in ("start", "input", "poll"):
        title = method.title()
        adapter = replace(adapter, f'"{method}"=>OtvUnified{title}', f'"{method}"=>OtvMenu{title}')
    return adapter, frontend
