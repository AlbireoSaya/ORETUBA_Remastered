"""Install OTV's route screen effect owner on the ordinary prepared frontend."""
from pathlib import Path

MODULE = Path(__file__).with_name("screen_effects.tjs")
HOOKS = (
    ("function otvQuakeStart(t)\n{", "function otvQuakeStart(t)\n{\n\tif(OtvScreenQuakeStart(t)) return;"),
    ("function otvQuakeEnd(t)\n{", "function otvQuakeEnd(t)\n{\n\tif(OtvScreenQuakeEnd(t)) return;"),
    ("if(OTV_QUAKE === null) return;\n\tOTV_QUAKE.phase", "if(OTV_QUAKE === null) return;\n\tif(OTV_QUAKE.source === true) { OtvScreenQuakeTick(); return; }\n\tOTV_QUAKE.phase"),
    ("if(OTV_QUAKE === null || OTV_QUAKE.left <= 0)", "if(OTV_QUAKE === null || OTV_QUAKE.source === true || OTV_QUAKE.left <= 0)"),
    ("function otvFlashStart(t)\n{", "function otvFlashStart(t)\n{\n\tif(OtvScreenFlashStart(t)) return;"),
    ("if(OTV_FLASH === null) return;\n\tif(OTV_FLASH.left", "if(OTV_FLASH === null) return;\n\tif(OTV_FLASH.source === true) { OtvScreenFlashTick(); return; }\n\tif(OTV_FLASH.left"),
    ("\tlayer.colorRect(0, 0, OTV_W, OTV_H, 0xffffff, OTV_FLASH.alpha);",
     "\tlayer.colorRect(0, 0, OTV_W, OTV_H, OTV_FLASH.source === true ? OTV_FLASH.rgb : 0xffffff, OTV_FLASH.alpha);"),
    ("\totvNoiseDraw(layer);\n\tif(OTV_MSG", "\totvNoiseDraw(layer);\n\tOtvScreenQuakeDraw(layer);\n\tif(OTV_MSG"),
    ('\tif(w.kind == "message_switch") return;', '\tif(w.kind == "screen_quake") { if(OTV_QUAKE === null) otvWake(); return; }\n'
     '\tif(w.kind == "screen_flash") { if(OTV_FLASH === null) otvWake(); return; }\n\tif(w.kind == "message_switch") return;'),
    ("function otvLoadScene(index, preserveStage)\n{", "function otvLoadScene(index, preserveStage)\n{\n\tOtvScreenReset();"),
    ("function otvCancelAll(reason)\n{", "function otvCancelAll(reason)\n{\n\tOtvScreenReset();"),
    ("function otvPrepareSceneSwitch()\n{", "function otvPrepareSceneSwitch()\n{\n\tOtvScreenReset();"),
)


def install(frontend):
    for anchor, replacement in HOOKS:
        if frontend.count(anchor) != 1:
            raise ValueError("Changed OTV screen effect installation anchor: " + anchor)
        frontend = frontend.replace(anchor, replacement)
    return MODULE.read_text(encoding="utf-8-sig") + "\n" + frontend

