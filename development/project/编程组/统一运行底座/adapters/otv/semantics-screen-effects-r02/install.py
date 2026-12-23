"""Compose the measured screen effects below the independent dialogue renderer."""
from pathlib import Path
import runpy

BASE = Path(__file__).resolve().parent.parent / "semantics-screen-effects-r01/install.py"


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Changed OTV Flash layer anchor: " + old)
    return text.replace(old, new)


def install(frontend):
    frontend = runpy.run_path(str(BASE))["install"](frontend)
    frontend = replace_once(frontend, "\totvFlashDraw(layer);",
        "\tif(OTV_FLASH !== null && OTV_FLASH.source !== true) otvFlashDraw(layer);")
    return replace_once(frontend, "\tOtvScreenQuakeDraw(layer);",
        "\tOtvScreenQuakeDraw(layer);\n"
        "\tif(OTV_FLASH !== null && OTV_FLASH.source === true) otvFlashDraw(layer);")

