"""Reuse the ordinary NP host for the retained chapter source and its audio tail."""
import importlib.util
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
OPENING = HERE.parent / "story-opening-20261121-r01"
BASE_HOST = HERE.parent / "host-opening-20261121-r01"


def prepare(runtime, request):
    profile = json.loads((HERE / "profile.json").read_bytes())
    defaults = profile["request"]
    if not request.keys() <= defaults.keys() | {"runId"}:
        raise ValueError("Unknown NP chapter request fields")
    for field in ("audit", "backendExe", "backendSha256"):
        if request.get(field, defaults[field]) != defaults[field]:
            raise ValueError("NP chapter request differs from its pinned profile")
    spec = importlib.util.spec_from_file_location("np_chapter_opening_base", OPENING / "prepare.py")
    opening = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(opening)

    class ChapterSidecar(opening.SourceSidecar):
        def terminal_disposition(self):
            if not self.protocol_errors and self.receipt and self.receipt.get("result") == "chapter_returned":
                row = self.receipt
                returned = row.get("chapter_return") or {}
                successor = row.get("successor") or {}
                if (returned.get("module"), returned.get("code")) != ("A01_A0", 0xC5C) or not successor:
                    return "failed", "NP_CHAPTER_RETURN_EVIDENCE_INCOMPLETE", "source"
                return "completed", "NP_CHAPTER_RETURNED", f"{successor['module']}@{successor['code']:#x}"
            return super().terminal_disposition()

    opening.SourceSidecar = ChapterSidecar
    result = opening.prepare(runtime, defaults | request)
    result["sidecar"].source_limit = 155
    source = Path(defaults["backendExe"]).parent.parent
    result["request"].update({
        "openingAdapter": opening.storage(OPENING / "adapter.tjs"),
        "baseHost": opening.storage(BASE_HOST / "adapter.tjs"),
        "chapterBgm": opening.storage(source / "chapter_bgm.tjs"),
    })
    return result


def sidecar_result(sidecar):
    return sidecar.summary()
