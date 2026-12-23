"""Attach the reviewed OTV Message/Window state to its ordinary frontend."""
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
BORROWED = Path(HERE.anchor) / "E盘暂存/codex借用/临时/unified-semantics-20261114"
REVIEWED = BORROWED / "executor2805/message-window-r05"
VISUAL = HERE.parent / "otv_visual_semantics_2915_r02.tjs"

SOURCE_PINS = {
    VISUAL: "81cb67707c785c31e49b58f13a302db9804e260afb00c07db3df879944b1903f",
    REVIEWED / "source-cp932-r05.tjs": "47540e59d9c8050ce4d0374f65aac66f23ed8065b8edc824bed6ecad9f5a85e7",
    REVIEWED / "otv_message_format_2805_r05.tjs": "f736925c892c020529fb303a8da03c8914ca97f15105c26a45868ea6275506cd",
    REVIEWED / "otv_message_semantics_2805_r05.tjs": "92876c08f919b7ad8c91043d8332af416ce40955f35a55c89dd615f6a3f8154c",
    REVIEWED / "otv_message_source_2805_r05.tjs": "d08a8ebd0706225a6a57e321ccb691a55d68c9e69bfcd63552572813f9a6e8b7",
    REVIEWED / "source-config-r02.tjs": "717063dc15e846eed38ab747c0d0193b2e21f28a98c8c9c5c72ec3cfa21e0bfa",
}


def replace_once(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f"Changed OTV Message/Window insertion point: {before}")
    return source.replace(before, after)


def install(frontend):
    modules = []
    for path, expected in SOURCE_PINS.items():
        blob = path.read_bytes()
        if sha256(blob).hexdigest() != expected:
            raise ValueError(f"Reviewed OTV Message/Window dependency changed: {path}")
        text = blob.decode("utf-8-sig").replace("\r\n", "\n")
        if path == VISUAL:
            # The ordinary eye bundle already defines the reviewed float32 helper.
            chunks = text.partition("function OtvVisual2915Get(")[2]
            text = "function OtvVisual2915Get(" + chunks.partition("function OtvVisual2915F32(")[0]
        modules.append(text)

    frontend = replace_once(frontend, "function otvMessageBegin(t)\n{",
                            "function otvMessageBegin(t)\n{\n"
                            "\tif(OtvNormalMessageApplies()) { OtvNormalMessageBegin(t); return; }")
    frontend = replace_once(frontend, "function otvDrawMessageTo(layer)\n{",
                            "function otvDrawMessageTo(layer)\n{\n"
                            "\tif(OtvNormalMessageApplies()) { OtvNormalMessageDraw(layer); return; }")
    window = '\tif(ty == "Window")\n\t{'
    frontend = replace_once(frontend, window, window + "\n"
                            "\t\tif(OtvNormalMessageApplies()) { OtvNormalWindowBegin(t); return; }")
    wait = '\tif(w.kind == "message")\n\t{'
    frontend = replace_once(frontend, wait, '\tif(w.kind == "window_source"\n'
                            '\t\t|| (w.kind == "message" && OtvNormalMessageApplies()))\n\t{\n'
                            '\t\tOtvNormalMessageFrame();\n\t\treturn;\n\t}\n' + wait)
    left = 'if(kind == "message") OTV_WAIT.left = OTV_AUTO ? 12 : 0;'
    frontend = replace_once(frontend, left,
                            'if(kind == "message" && !OtvNormalMessageApplies()) OTV_WAIT.left = OTV_AUTO ? 12 : 0;')
    click = '\tif(OTV_WAIT.kind == "message")\n\t{'
    frontend = replace_once(frontend, click, click + "\n"
                            "\t\tif(OtvNormalMessageApplies()) { OTV_NORMAL_MESSAGE_PRESS = true; return; }")
    reveal = "\tif(OTV_MSG !== null && OTV_MSG.done != true)\n\t{\n\t\tOTV_MSG.reveal += 6;"
    frontend = replace_once(frontend, reveal, "\tif(OtvNormalMessageApplies()) OtvNormalMessageTick();\n"
                            + reveal.replace("if(", "else if(", 1))
    reset = "\tOTV_MSG = null;"
    if frontend.count("\n" + reset) != 3:
        raise ValueError("Changed OTV source reset sites")
    frontend = frontend.replace("\n" + reset, "\n" + reset + "\n\tOtvNormalMessageReset();")
    # Module initializer executes after the existing float32 helper is parsed.
    glue = (HERE / "message_window.tjs").read_text(encoding="utf-8-sig")
    return "\n".join((*modules, glue, frontend))
