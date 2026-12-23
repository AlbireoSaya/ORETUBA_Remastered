"""Compare admitted OTV Sprite calls with CPU draw submissions and r07 raster geometry."""
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
from unittest.mock import patch

import numpy as np
from PIL import Image


HERE = Path(__file__).resolve().parent
SCENES = HERE.parent / "场景"
PROJECT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
LIB = HERE.parents[4] / "游戏资源库/五源定稿候选/统一取件-r07"
NATIVE = Path(r"X:\E盘暂存\codex借用\临时\unified-semantics-20261114\otv-20261121")
sys.path[:0] = [str(NATIVE / "source-flash-texture1-r01"), str(LIB)]
from service_library import Library
from probe_sprite import FlashGuest, MotionGuest
from native_sprites import SpriteGuest, compact, site
from probe_asset import MEDIA, cpk, EXPECTED_ELF


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def admitted():
    calls = []
    for path in sorted(SCENES.glob("*.json")):
        scene = json.loads(path.read_bytes())
        for action in scene["calls"]:
            if action["operation"]["native"] == "Sprite":
                calls.append((path.stem, action, scene["source_manifest"]["sha256"]))
    return calls


def geometry(task, width, height):
    fields = task["fields"]
    texture = fields["Texture"]
    seed = MotionGuest.__init__
    def seed_requested_texture(guest, unused_texture_ids):
        # Only generalize the pre-existing test fixture's resident texture ID.
        seed(guest, (texture,))
    with patch.object(MotionGuest, "__init__", seed_requested_texture):
        guest = FlashGuest(True, {"original_cpu": {"width": width, "height": height}})
    guest.issue("Sprite", fields)
    advanced = guest.frame()
    for _ in range(5):
        if advanced:
            break
        guest.update()
        advanced = guest.frame()
    assert advanced
    native_row, = guest.sample()["rows"]
    row, = compact(guest)
    assert row["texture"] == texture and row["priority"] == fields["Priority"]
    ports = guest.draw_row(native_row)
    vertices = next(port["vertices"] for port in ports if port["port"] == "vertex_stream")
    matrix = next(port["values"] for port in ports if port.get("name") == "wvp")
    uv_scale = next(port["values"] for port in ports if port.get("name") == "uvScale")
    indices = next(port["index_count"] for port in ports if port["port"] == "draw")
    assert indices == 6 and uv_scale == [1, 1]
    assert vertices == [[0,0,0,0],[width,0,1,0],[0,height,0,1],[width,height,1,1]]
    pixels = []
    for x, y, u, v in vertices:
        clip = np.array([x,y,0,1.]) @ np.array(matrix).reshape(4,4)
        pixels.append([round(float((1 + clip[0] / clip[3]) * 480), 3),
                       round(float((1 - clip[1] / clip[3]) * 272), 3)])
    return {"resident_row":row, "vertices_xyuv":vertices, "wvp":matrix, "uv_scale":uv_scale,
            "index_count":indices, "projected_corners_960x544":pixels}


def white_reveal():
    guest = SpriteGuest((1,914))
    rows = []
    for task, kind in ((750,"Sprite"),(770,"Sprite"),(780,"SpriteDelete")):
        guest.issue(kind, site(kind,"M02_07","Task" + str(task))["fields"])
        for tick in range(40):
            if tick:
                guest.update()
            advanced = guest.frame()
            if advanced or tick in (0,1,12,24):
                rows.append({"task":task, "update":tick, "advanced":advanced, "rows":compact(guest)})
            if advanced:
                break
        assert advanced
    assert [(r["texture"],r["instance"]) for r in rows[-1]["rows"]] == [(914,914)]
    assert rows[-1]["update"] == 25
    return rows


def crop_comparison(native, highres, crop):
    a = np.asarray(native.convert("RGB").resize((960,544),Image.Resampling.LANCZOS,crop)).astype("f")
    candidates = {"source_projected":[v * 2 for v in crop],
                  "centered_on_screen":[7,181,1927,1269],"whole_image":[0,0,1934,1450]}
    result = {}
    for key, box in candidates.items():
        b = np.asarray(highres.convert("RGB").resize((960,544), Image.Resampling.LANCZOS, box))
        result[key] = {"source_box_hd":box,"mean_rgb_error_0_255":float(np.abs(a-b).mean())}
    return result


def main():
    tasks = admitted()
    source_names = {sc for sc, _, _ in tasks}
    requests = {a["resources"][0]["binding"]["requested_id"] for _,a,_ in tasks}
    previous = Path.cwd()
    try:
        os.chdir(MEDIA)
        cg = cpk.load("CG.cpk")
        pictures = {entry.id:(entry.filename,entry.toc_index,cg.file_bytes(entry.toc_index))
                    for entry in cg.file_infos() if entry.id in requests}
        scripts = cpk.load("SCRIPT.cpk")
        sources = {e.filename:scripts.file_bytes(e.toc_index) for e in scripts.file_infos() if e.filename in source_names}
    finally:
        os.chdir(previous)
    rows, images = [], {}
    with Library(LIB) as lib, sqlite3.connect((LIB/"catalog.sqlite3").as_uri()+"?mode=ro&immutable=1",uri=True) as db:
        for scene, call, source_hash in tasks:
            loc = call["coordinate"]
            assert sha(sources[scene]) == source_hash
            assert sha(sources[scene][loc["start"]:loc["end"]]) == loc["sha256"]
            use, = [x for x in call["resources"] if x["role"]=="stage-sprite"]
            task = site("Sprite", scene, loc["task"])
            assert (task["start"], task["end"]) == (loc["start"],loc["end"])
            tex = use["binding"]["requested_id"]
            assert task["fields"]["Texture"] == tex
            name,toc,raw = pictures[tex]
            key = "CG.cpk::"+name
            assert key == use["asset_key"]
            if key not in images:
                original = Image.open(io.BytesIO(raw)).convert("RGBA")
                alias, = db.execute("select raw_sha256 from asset_alias where source='OTV' and asset_key=?",(key,)).fetchone()
                assert alias == sha(raw)
                images[key] = {"cg_id":tex,"toc":toc,"png_sha256":alias,"size":list(original.size),
                               "rgba8_sha256":sha(original.tobytes())}
            binding = lib.resolve("index:"+str(use["use_id"]))
            assert binding["source"]=="OTV" and binding["scene"]==scene and binding["asset_key"]==key
            size = images[key]["size"]
            assert binding["geometry"]["native_size"] == size
            draw = geometry(task,*size)
            rows.append({"source":"OTV","scene":scene,"site":loc["site"],"source_byte_start":loc["start"],
                         "source_byte_end":loc["end"],"source_task_sha256":loc["sha256"],"source_script_sha256":source_hash,
                         "original_gate":call["condition"],"use_id":use["use_id"],"asset_key":key,
                         "source_sprite_fields":task["fields"],"r07_canonical":binding["canonical_id"],
                         "r07_geometry":binding["geometry"],"native_draw":draw})
        mis, = [r for r in rows if r["use_id"]==84831]
        points = mis["native_draw"]["projected_corners_960x544"]
        assert points == [[-3.5,-.5],[963.5,-.5],[-3.5,724.5],[963.5,724.5]]
        native = Image.open(io.BytesIO(pictures[914][2]))
        target = lib.resolve("index:84831")
        donor = lib.resolve("index:84789")
        alternate = lib.resolve("index:84819")
        assert alternate["canonical_id"]==donor["canonical_id"] and donor["asset_key"]==target["asset_key"]
        assert donor["operation"]==target["operation"]=="file" and len(donor["parts"])==1
        hd = Image.open(donor["parts"][0]["path"])
        assert hd.size==(1934,1450) and native.size==(967,725)
        crop = [-points[0][0],-points[0][1],960-points[0][0],544-points[0][1]]
        desired = dict(target["geometry"],raster_size=list(hd.size),texture_scale=[2.,2.])
        upgrade={"call_id":"index:84831","source":"OTV","scene":mis["scene"],"site":mis["site"],
                 "asset_key":target["asset_key"],"current_canonical":target["canonical_id"],
                 "desired_canonical":donor["canonical_id"],"existing_same_asset_hd_calls":[84789,84819],
                 "current_geometry":target["geometry"],"desired_geometry":desired,
                 "original_conditions_and_gate":target["original_request_and_gate"],
                 "native_pixel_viewport_box":crop,"sampling_check":crop_comparison(native,hd,crop)}
    assert len(rows)==47 and len(images)==8
    return {"source":"OTV","scope":"All ordinary Sprite calls in the 28 admitted OTV scenes. Each factory case uses one already resident original texture; original CPU draw through the captured GPU submission. Final device pixels, arrival and state from adjacent tasks need a route recording.",
            "cpu_fixture_elf_sha256":EXPECTED_ELF,"render_viewport":[960,544],"textures":images,"calls":rows,
            "mis73_upgrade_candidate":upgrade,"white_reveal_controlled_native_steps":white_reveal()}


if __name__=="__main__":
    print(json.dumps(main(),ensure_ascii=False,indent=2))
