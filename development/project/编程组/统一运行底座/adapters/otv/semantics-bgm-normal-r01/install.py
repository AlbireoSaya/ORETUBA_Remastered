"""Bind the OTV-only BGM service to a fresh ordinary run."""
from hashlib import sha256
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = (Path(r"X:\E盘暂存\codex借用") /
         "ISSUE-20261011-02/dispatch-20261101-node5-otv-source-library-runtime/"
         "candidate/runtime27lib/game/assets/otv/audio/bgm")


def prepare_assets(runtime_dir):
    """Reuse checked Vorbis payloads; write only the source ADX loop sidecars."""
    config = json.loads((HERE/"media.json").read_text("utf8"))
    dest = Path(runtime_dir)/"resource-task/cache/resources/assets/otv/audio/bgm-native-r01"
    dest.mkdir(parents=True, exist_ok=True)
    verified = {}
    for track, (content_hash,first,last) in config.items():
        name = f"bgm{int(track):03d}.ogg"
        source = CACHE/name
        target = dest/name
        if sha256(source.read_bytes()).hexdigest() != content_hash:
            raise ValueError(f"Changed OTV BGM storage {name}")
        sidecar = target.with_suffix(".ogg.sli")
        if target.exists() or sidecar.exists():
            raise FileExistsError(f"Fresh OTV BGM media staging required: {target}")
        verified[track] = (source,target,sidecar,first,last,content_hash)
    receipts = []
    for track, (source,target,sidecar,first,last,content_hash) in verified.items():
        os.link(source,target)
        with sidecar.open("xb") as fp:
            fp.write(f"LoopStart={first}\nLoopLength={last-first}\n".encode("ascii"))
        receipts.append(dict(cue=int(track),source=str(source),path=str(target),sha256=content_hash,
                             loop_start=first,loop_end_exclusive=last,sidecar_bytes=sidecar.stat().st_size))
    return receipts


def install(frontend):
    def add(anchor, addition):
        nonlocal frontend
        if frontend.count(anchor) != 1:
            raise ValueError("Missing or ambiguous ordinary BGM insertion point: " + anchor)
        frontend = frontend.replace(anchor, anchor + "\n\t" + addition)

    add('if(ty == "BgmPlay")\n\t{', "\tif(OtvBgmNativeDispatch(t)) return;")
    add('if(ty == "BgmStop")\n\t{', "\tif(OtvBgmNativeDispatch(t)) return;")
    add("function otvBgmFadeTick()\n{", "OtvBgmNativeTick();")
    add('\totvLog("CANCEL reason=" + reason + " n=" + n + " bgm=" + bgm + " voice=" + voice\n\t\t+ " se=" + se + " tick=" + OTV_TICK);',
        "OtvBgmNativeCancel();")
    add("function OtvNormalEntryStateCapture()\n{",
        'if(OtvBgmNativeTransitionActive()) { OtvNormalEntryStateSetError("normal_entry_bgm_native_fade_active"); return null; }')
    return (HERE/"bgm_task.tjs").read_text("utf8") + "\n" + frontend

