"""Match the recorded save, restore, and branch cues against original r05 audio."""
from pathlib import Path
import json
import runpy
import sqlite3
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
ALIGN = HERE.parent / "连续原录对齐-r01/原录对齐.py"
BGM_MEMBERS = ("bgm82", "bgm84a", "bgm84b", "bgm83a", "bgm83b", "bgm01a", "bgm01b", "bgm11a", "bgm11b")
SOURCE_MEMBERS = (*(f"BGM.LPK/{name}" for name in BGM_MEMBERS),
                  "SE.LPK/se836", "SE.LPK/se785", "SE.LPK/se503", "VOICE.LPK/kaz1099")
HELD_WINDOWS = (
    ("c_save_before", "r06", 1077.2, 1078.15, ("BGM",)),
    ("c_restore_after", "r07", 921, 922.4, ("BGM",)),
    ("c_restore_hold", "r07", 927, 928.4, ("BGM",)),
    ("e_save_before", "r07", 702, 703.4, ("BGM",)),
    ("e_return_after_save", "r07", 738, 739.4, ("BGM",)),
    ("e_restore_after", "r07", 1304, 1305.4, ("BGM",)),
    ("e_restore_hold", "r07", 1315, 1316.4, ("BGM",)),
    ("d2_first_held", "r07", 940, 941.4, ("BGM",)),
    ("e_revisit_query", "r07", 1136, 1137.4, ("BGM",)),
    ("natural_03a_before_save", "r07", 869, 870.4, ("BGM", "se836")),
    ("restored_03a_first_visible_hold", "r07", 1411, 1412.4, ("BGM", "se836")),
    ("restored_03a_later_hold", "r07", 1430, 1431.4, ("BGM", "se836")),
    ("f2_held", "r07", 1340, 1341.4, ("BGM",)),
    ("natural_03a_bathroom_loop", "r07", 849, 850.4, ("BGM", "se836")),
    ("e_restore_held_kaz_window", "r07", 1304, 1305.4, ("kaz1099",)),
)
ONSET_WINDOWS = (
    ("kaz1099_natural", 680, 708, "kaz1099"),
    ("kaz1099_restore", 1295, 1325, "kaz1099"),
    ("f2_se503", 1324.3, 1332, "se503"),
    ("natural_03a_se785_first", 839, 844, "se785"),
    ("natural_03a_se785_second", 844.3, 848, "se785"),
    ("restored_03a_se785_control", 1394.4, 1403, "se785"),
)


def originals(alignment, pcm):
    catalog = alignment["ASSETS"] / "catalog.sqlite3"
    assets = {}
    with sqlite3.connect(catalog.as_uri() + "?mode=ro", uri=True) as db:
        for key in SOURCE_MEMBERS:
            asset = f"OT:{key}.ogg"
            path, digest = db.execute("""
                select distinct media_object.relative_path, media_object.byte_sha256
                from asset_call join asset_part using (canonical_id)
                join media_object using (object_id)
                where asset_call.asset_key = ? and asset_part.part = 'main'
            """, (asset,)).fetchone()
            file = alignment["ASSETS"] / path
            assert alignment["digest"](file) == digest
            assets[asset] = (pcm(["-i", str(file)]), digest)
    return assets


def held_candidates(tool, assets, capture, keywords):
    rms = float(np.sqrt(np.mean(capture ** 2)))
    results = []
    if rms >= 1e-7:
        for key, (source, digest) in assets.items():
            if not any(label in key for label in keywords) or len(capture) > len(source):
                continue
            match = tool["match"](source, capture, 0., 0.)
            results.append((round(match["normalized_match"], 6), key,
                            match["recording_zero_estimate_s"], digest))
    return rms, sorted(results, reverse=True)[:5]


def onset_samples(alignment, tool, keyword, source, capture, start):
    rate = tool["RATE"]
    if keyword == "se503":
        # The short attack needs smaller disjoint windows to isolate it from the menu.
        step = round(.12 * rate)
        blocks = [(ofs, source[ofs:ofs + step]) for ofs in range(0, len(source) - step + 1, step)]
        floor = .000005
    else:
        blocks, floor = alignment["audio_windows"](source), .00002
    return [tool["match"](capture, block, start, offset / rate)
            for offset, block in blocks if np.mean(block ** 2) > floor]


def measure():
    alignment = runpy.run_path(str(ALIGN))
    settings = alignment["read_json"](HERE / "分段录像范围.json")
    _, tool = alignment["audio_tool"](settings)
    files = {id_: alignment["ROOT"] / item["path"] for id_, item in settings["recordings"].items()}
    assets = originals(alignment, tool["pcm"])
    result = {}
    for name, recording, a, b, keywords in HELD_WINDOWS:
        capture = alignment["pcm_clip"](tool["pcm"], files[recording], a, b)
        rms, candidates = held_candidates(tool, assets, capture, keywords)
        result[name] = {"recording": recording, "range_s": [a, b], "rms": rms, "candidates": candidates}
    for name, start, end, keyword in ONSET_WINDOWS:
        asset, = [key for key in assets if keyword in key]
        source, digest = assets[asset]
        capture = alignment["pcm_clip"](tool["pcm"], files["r07"], start, end)
        rate = tool["RATE"]
        result[name] = {
            "recording": "r07", "range_s": [start, end], "sha256": digest, "asset": asset,
            "sample_rate": rate, "source_duration_s": len(source) / rate,
            "windows": onset_samples(alignment, tool, keyword, source, capture, start),
        }
    return result


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(measure(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
