"""Stage the OTV-only character module into an explicitly selected candidate."""
import hashlib
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
OTV = HERE.parent
S = Path(r"X:\E盘暂存\codex借用\临时\unified-semantics-20261114")
LEGACY = OTV / "runtime"
FRONT_PORTS = ("character_normal.tjs", "exact_members.tjs")
REVIEWED = {
    OTV / "otv_character_semantics_2920_r01.tjs":
        "1d4d5fb1fd71e20f7e8dcddc73ab5df76d54ca17dc0114be3c894fda02f5d460",
    OTV / "otv_character_semantics_2920_curves_r02.tjs":
        "a0fcd26aa9d11cd556d6a5d211ec121056f1d2e31d667f4e9764999ce2170154",
    OTV / "otv_character_semantics_2920_layer_r03.tjs":
        "11595b9f807885e84aeb3e9781a69fcc0105fd9ced14577f43d0cec51b37981d",
    OTV / "otv_character_semantics_2920_action_data_r03.tjs":
        "19a5b12f3bbb09419b0efe1d978d1cc2a51ea8f378a819041c435250af1024a4",
    S / "otv-misaki-product-2920/action655-r02/otv_character_semantics_2920_action655_r04_data.tjs":
        "730c460c70909c5ed12cc17efd862586fc2eb626277a146b9e6d70e9ddb4d25b",
}


def patch(source, anchor, new):
    if source.count(anchor) != 1:
        raise ValueError("Changed OTV character port: " + anchor)
    return source.replace(anchor, new)


def after(source, anchor, new):
    return patch(source, anchor, anchor + new)


def module_inputs():
    return [Path(__file__), *[HERE / p for p in FRONT_PORTS], *REVIEWED,
            LEGACY / "otv_character_lifecycle_adapter.tjs", LEGACY / "otv_character_geo_bridge.tjs"]


def put(path, text):
    with path.open("x", encoding="utf-8", newline="\n") as out:
        out.write(text)


def install(front, run):
    """Use an explicit profile opt-in. Other runtime entry points keep their modules."""
    run = Path(run)
    for path, expected in REVIEWED.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Reviewed OTV character module changed: " + str(path))
    for path in [*REVIEWED, *[HERE / p for p in FRONT_PORTS]]:
        with path.open("rb") as source, (run / path.name).open("xb") as target:
            shutil.copyfileobj(source, target)

    load = '\n'.join(f'\tOtvUExec("{path.name}");' for path in REVIEWED)
    load += '\n' + '\n'.join(f'\tOtvUExec("{p}");' for p in FRONT_PORTS)
    load += '\n\tOtvNormalCharInstall();\n\tOtvUExec("otv_normal_char_lifecycle.tjs");'
    front = patch(front, '\tOtvUExec("otv_character_lifecycle_adapter.tjs");', load)
    front = patch(front, '\tOtvUExec("otv_character_geo_bridge.tjs");',
                  '\tOtvUExec("otv_normal_char_geometry.tjs");')
    front = patch(front, 'if(hasResHook) OtvResHookTask(t);',
                  'if(hasResHook && !OtvNormalCharResource(t)) OtvResHookTask(t);')
    front = patch(front, '\tif(w.kind == "actor_idle")',
                  '\tif(w.kind == "c2920_action")\n\t{\n\t\tif(otvC2920LayerWaitPoll()) otvWake();\n\t\treturn;\n\t}\n\tif(w.kind == "actor_idle")')
    array_marker = "\tOTV_CHARS = [];"
    if front.count(array_marker) != 2:
        raise ValueError("Changed OTV character reset count")
    front = front.replace(array_marker, "\totvC2920LayerCancel();\n" + array_marker)

    lifecycle = (LEGACY / "otv_character_lifecycle_adapter.tjs").read_text("utf-8-sig")
    lifecycle = after(lifecycle, "function otvClOpen(t, isBs)\n{",
                      "\n\tOtvNormalCharValidateOpen(t);")
    lifecycle = patch(lifecycle,
                      '\tif(!otvClSetResFields(c, res, name, number)) { otvClFail("char_image"); return false; }',
                      '\tvar image = OtvNormalCharOpenImage(t,spec,res,name);\n'
                      '\tif(!otvClSetResFields(c,image.path,image.name,number)) { otvClFail("char_image"); return false; }\n'
                      '\tname = image.name;')
    lifecycle = patch(lifecycle, '\tc.occluded = 0;\n\totvClLog("CHAR op="',
                      '\tc.occluded = 0;\n\tOtvNormalCharBind(c,t,spec);\n\totvClLog("CHAR op="')
    begin = lifecycle.index("function otvClMove(t)")
    end = lifecycle.index("function otvClActionOne(t", begin)
    lifecycle = lifecycle[:begin] + "function otvClMove(t) { OtvNormalCharMove(t); }\n" + lifecycle[end:]
    for fun, hook in {"Action": "StartTask", "ActionEnd": "ActionEnd", "Wait": "Wait",
                      "Stop": "Stop"}.items():
        lifecycle = after(lifecycle, f"function otvCl{fun}(t)\n{{",
                          f"\n\tif(otvC2920Layer{hook}(t)) return;")
    lifecycle = after(lifecycle, "function otvClDelete(t)\n{",
                      "\n\totvC2920LayerBeforeDelete(t);")
    lifecycle = patch(lifecycle, "\tvar fade = otvClFadeFrames(t);",
                      "\tvar fade = OtvNormalCharDeleteUpdates(t, otvClFadeFrames(t));")
    lifecycle = after(lifecycle, "function otvClTick()\n{",
                      "\n\totvC2920LayerBeforeTick();")
    lifecycle = patch(lifecycle, "\n}\n\nfunction otvClAddObstacle",
                      "\n\totvC2920LayerAfterTick();\n}\n\nfunction otvClAddObstacle")
    draw = '\t\tlayer.operateStretch(dx, dy, w, h, c.layer, 0, 0, w, h, omAlpha,'
    if lifecycle.count(draw) != 2:
        raise ValueError("Changed OTV sorted character draw ports")
    lifecycle = lifecycle.replace(draw, '\t\tif(OtvNormalCharDraw(layer,c)) continue;\n' + draw)
    put(run / "otv_normal_char_lifecycle.tjs", lifecycle)

    geo = (LEGACY / "otv_character_geo_bridge.tjs").read_text("utf-8-sig")
    geo = patch(geo, 'for(var i = 0; i < OTV_CHARS.count; i++)\n\t{\n\t\tvar c = OTV_CHARS[i];',
                'var order = otvClDrawOrder();\n\tfor(var i = 0; i < order.count; i++)\n\t{\n\t\tvar c = OTV_CHARS[order[i]];')
    geo = patch(geo, '\t\tlayer.operateStretch(g.x + c.actionX',
                '\t\tif(OtvNormalCharDraw(layer,c)) continue;\n\t\tlayer.operateStretch(g.x + c.actionX')
    put(run / "otv_normal_char_geometry.tjs", geo)
    return front
