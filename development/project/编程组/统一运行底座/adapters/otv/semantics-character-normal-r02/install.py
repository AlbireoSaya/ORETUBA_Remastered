"""Opt in only the checked M09 episode on top of the ordinary OTV consumer."""
from hashlib import sha256
import importlib.util
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
OTV = HERE.parent
BASE = OTV / "semantics-character-normal-r01"
LEGACY = OTV / "runtime"
MODULES = (HERE / "episode.tjs", HERE / "episode_plan.tjs")
R01_MODULES = {
    BASE / "character_normal.tjs": "0425f5d5447096954df4cc1c5c2c021fbff1942e97629576346e1ebdca407fc9",
    BASE / "exact_members.tjs": "d6025db2ff5e97d9372bcdb104a82027798fbd2214b19fe0d55591af6e5fb107",
}


def support_module():
    spec = importlib.util.spec_from_file_location("otv_checked_character_r01", BASE / "install.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


r01 = support_module()
patch = r01.patch
after = r01.after
put = r01.put


def module_inputs():
    return [Path(__file__), *MODULES, *R01_MODULES, *r01.REVIEWED,
            LEGACY / "otv_character_lifecycle_adapter.tjs", LEGACY / "otv_character_geo_bridge.tjs"]


def stage(run):
    for path, expected in (r01.REVIEWED | R01_MODULES).items():
        if sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Reviewed OTV character file changed: " + str(path))
    for path in [*r01.REVIEWED, *R01_MODULES, *MODULES]:
        with path.open("rb") as src, (run / path.name).open("xb") as out:
            shutil.copyfileobj(src, out)


def frontend(front):
    loads = '\n'.join(f'\tOtvUExec("{p.name}");' for p in [*r01.REVIEWED, *R01_MODULES, *MODULES])
    loads += '\n\tOtvNormalCharInstall();\n\tOtvUExec("otv_char_r02_lifecycle.tjs");'
    front = patch(front, '\tOtvUExec("otv_character_lifecycle_adapter.tjs");', loads)
    front = patch(front, '\tOtvUExec("otv_character_geo_bridge.tjs");',
                  '\tOtvUExec("otv_char_r02_geometry.tjs");')
    front = patch(front, '\t\totvExecTask(t);',
                  '\t\tOtvCharR02Before(t);\n\t\totvExecTask(t);\n\t\tOtvCharR02After(t);')
    front = after(front, "function otvEndTask(t)\n{", "\n\tOtvCharR02ClearCompleted(t.id);")
    front = after(front, '\totvLog("WAKE sc=" + w.sc + " id=" + w.id + " kind=" + w.kind + " tick=" + OTV_TICK);',
                  "\n\tOtvCharR02ClearCompleted(w.id);")
    front = patch(front, '\tif(w.kind == "actor_idle")',
                  '\tif(w.kind == "c2920_action" && OtvCharR02Active())\n\t{\n'
                  '\t\tif(otvC2920LayerWaitPoll()) otvWake();\n\t\treturn;\n\t}\n'
                  '\tif(w.kind == "actor_idle")')
    front = patch(front, 'if(hasResHook) OtvResHookTask(t);',
                  'if(hasResHook && !(OtvCharR02Active() && OtvNormalCharResource(t))) OtvResHookTask(t);')
    front = after(front, "function otvCancelAll(reason)\n{", '\n\tOtvCharR02Drop("cancel",false);')
    front = after(front, "function otvLoadScene(index, preserveStage)\n{",
                  '\n\tOtvCharR02Drop("scene",preserveStage==true);')
    return front


def lifecycle(source):
    source = after(source, "function otvClOpen(t, isBs)\n{",
                   "\n\tif(OtvCharR02Active()) OtvNormalCharValidateOpen(t);")
    image = '\tif(!otvClSetResFields(c, res, name, number)) { otvClFail("char_image"); return false; }'
    source = patch(source, image,
                   '\tif(OtvCharR02Active())\n\t{\n\t\tvar image=OtvNormalCharOpenImage(t,spec,res,name);'
                   '\n\t\tres=image.path; name=image.name;\n\t}\n' + image)
    source = patch(source, '\tc.occluded = 0;\n\totvClLog("CHAR op="',
                   '\tc.occluded = 0;\n\tif(OtvCharR02Active()) OtvNormalCharBind(c,t,spec);\n\totvClLog("CHAR op="')
    source = after(source, "function otvClMove(t)\n{",
                   "\n\tif(OtvCharR02Active()) { OtvNormalCharMove(t); return; }")
    for name, hook in (("Action","StartTask"),("ActionEnd","ActionEnd"),("Wait","Wait")):
        source = after(source, f"function otvCl{name}(t)\n{{",
                       f"\n\tif(OtvCharR02Active() && otvC2920Layer{hook}(t)) return;")
    source = patch(source, '\tvar fade = otvClFadeFrames(t);',
                   '\tvar fade = OtvCharR02ClearFrames(t,otvClFadeFrames(t));')
    source = after(source, "function otvClTick()\n{", "\n\tif(OtvCharR02Active()) otvC2920LayerBeforeTick();")
    return patch(source, "\n}\n\nfunction otvClAddObstacle",
                 "\n\tif(OtvCharR02Active()) otvC2920LayerAfterTick();\n}\n\nfunction otvClAddObstacle")


def geometry(source):
    source = patch(source, 'for(var i = 0; i < OTV_CHARS.count; i++)\n\t{\n\t\tvar c = OTV_CHARS[i];',
                   'var scoped = wantBs != true && OtvCharR02Active();\n'
                   '\tvar order = scoped ? otvClDrawOrder() : null;\n'
                   '\tfor(var i = 0; i < OTV_CHARS.count; i++)\n\t{\n'
                   '\t\tvar c = OTV_CHARS[scoped ? order[i] : i];')
    return patch(source, '\t\tlayer.operateStretch(g.x + c.actionX',
                 '\t\tif(scoped && OtvNormalCharDraw(layer,c)) continue;\n'
                 '\t\tlayer.operateStretch(g.x + c.actionX')


def install(front, run):
    run = Path(run)
    transformed = frontend(front)
    stage(run)
    for base, name, install_hooks in (
        ("otv_character_lifecycle_adapter.tjs","otv_char_r02_lifecycle.tjs",lifecycle),
        ("otv_character_geo_bridge.tjs","otv_char_r02_geometry.tjs",geometry),
    ):
        put(run/name, install_hooks((LEGACY/base).read_text("utf-8-sig")))
    return transformed
