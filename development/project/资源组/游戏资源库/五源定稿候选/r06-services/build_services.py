"""Freeze service-media relationships using exact original source positions."""

import argparse
from contextlib import ExitStack, closing
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

from service_library import Library, key_json, readonly, sha

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
LIB = HERE.parent.parent
BASE = HERE.parent / "r05"
PROJECT = LIB.parents[1]
SCRIPT = LIB.parent / "剧本/Godot正式剧本/逐场演出"
INSTALL = ROOT / "成品/我们没有翅膀_Godot试玩/formal_data"
PROGRAM = ROOT / "临时/Godot-build16-r04-素材接入-r01"
MAPPING = PROGRAM / "mapping"
ORIGINAL = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/ota-3220-gallery")
TOOLS = ROOT / "工具/lucifen/Lucifen-Tools"
PYAV = ORIGINAL.parents[1] / "five-source-used-assets-20261122/shared-media/lib"
DAT_KEY = "ota:sys.lpk:sr.dat"
LOGO_KEY = "ota:sys.lpk:sr_logo.elg"
BG_KEY = "ota:pic.lpk:bg72.elg"
BGM_KEY = "ota:bgm.lpk:bgm102.ogg"

BASE_SHA = "42ff4111be163ff405ac681f357e6800e953048e90f96c2c33812961622aaf93"
DAT_SHA = "910bf72ca067fc7bd22cbfb4530415de9d1d1624661c672f30b9c8d181a2d82f"
LOGO_SOURCE_SHA = "ffff2b6aa3bd156bdf36b67a944eed2b0d6434e83d6eb8204f1b78ef937c1544"
LOGO_PNG_SHA = "b14bea848ecc12d2ce1cc51398e2f32e0cd578ed5546d9fccd77bd8155fb50d2"
SCOPE_SHA = {"场景.jsonl": "ba5287e1a6e1de957c238128a1ab349c9601f5ba89fe2d7e935458d1b3c8b953",
             "用点.jsonl": "bf4f5d1f7c71d796fbdfe033c22bc369c8e59f03149aae039e7423ded21f6792"}
OT_CREDIT_PARENTS = (("s01_15b.sob", 8484), ("s01_17a.sob", 17292), ("s02_15c.sob", 63288),
                     ("s03_21c.sob", 10976), ("s04_27a.sob", 20544))
OTR_SITE_ONLY = {"otr-23a-open": ("s03_23a.tob", (696923, 696924, 696925)),
                 "otr-04c-open": ("s03c_04c.tob", (699647, 699648, 699650))}


def require(condition, context):
    if not condition:
        raise ValueError(context)


def read(path):
    return json.loads(path.read_bytes().decode("utf-8-sig"))


def lines(path):
    with path.open(encoding="utf-8-sig") as stream:
        yield from map(json.loads, stream)


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def rel(path):
    return (path.relative_to(ROOT) if path.is_relative_to(ROOT) else path).as_posix()


def locate(blob, locator):
    for part in locator:
        blob = blob[part]
    return blob


def coordinate(kind, offset):
    return {"coordinate": kind, "offset": offset}


def file_record(db, canonical_id):
    result = db.execute("""
        SELECT a.kind,a.operation,p.part,o.*
        FROM canonical_asset a JOIN asset_part p USING(canonical_id)
        JOIN media_object o USING(object_id) WHERE a.canonical_id=?
    """, (canonical_id,)).fetchall()
    require(len(result) == 1 and result[0]["operation"] == "file" and result[0]["part"] == "main", canonical_id)
    return dict(result[0])


def source_use(db, use):
    data = db.execute("SELECT * FROM asset_call WHERE use_id=?", (use,)).fetchall()
    require(len(data) == 1, use)
    return dict(data[0])


def source_fields(call):
    return {
        "source": call["source"], "scene": call["scene"], "site": json.loads(call["site_json"]),
        "asset_key": call["asset_key"], "original_use_id": call["use_id"], "original_call_id": call["call_id"],
        "status": call["selection_status"], "canonical_id": call["canonical_id"],
        "geometry": json.loads(call["geometry_json"] or "{}") or {},
        "original_request_and_gate": json.loads(call["original_ref_json"]),
    }


def archive_handle(path, stack):
    import lpk_media

    handle = lpk_media.load(str(path), "Ore-tachi ni Tsubasa wa Nai AfterStory")
    stack.callback(handle["f"].close)
    stack.callback(handle["mm"].close)
    return handle


def read_original(path, handle, member):
    import lpk_media

    info = lpk_media.info(handle, member)
    return lpk_media.read(handle, member), {"archive": path.as_posix(), "member": info["name"], "offset": info["off"],
                                            "stored_bytes": info["sc"], "member_bytes": info["so"]}


def raw_hash(data):
    return sha256(data).hexdigest()


def dat_lines(raw):
    offset = 0
    picks = []
    for number, raw_line in enumerate(raw.splitlines(keepends=True), 1):
        text = raw_line.decode("cp932").strip()
        m = re.fullmatch(r'(grp|gtext) .*"(SYS/[0-9A-Z_.]+\.ELG)"', text, re.I)
        if m:
            native_command, name = m.groups()
            member = name.split("/")[1].casefold()
            picks.append({"line": number, "source_bytes": [offset, offset + len(raw_line)],
                          "raw_line_sha256": raw_hash(raw_line), "command": native_command, "original_name": name,
                          "asset_key": "ota:sys.lpk:" + member, "member": member})
        offset += len(raw_line)
    require([x["member"] for x in picks] == [f"sr_{i:02d}.elg" for i in range(1, 25)] + ["sr_logo.elg"],
            "original staff-media command set")
    return picks


def render_source(path, elg, expected):
    from elg2png import Reader
    from PIL import Image
    from materialize import image_facts

    raw = Path(expected["asset"])
    require(sha(raw) == expected["asset_sha256"] and raw_hash(elg) == expected["source_sha256"], expected["entry"])
    reader = Reader(elg)
    with reader.decode() as original, original.convert("RGBA") as rgba:
        require(reader.p == len(elg) and list(rgba.size) == expected["dimensions"], expected["entry"])
        with Image.open(path) as saved, saved.convert("RGBA") as copy:
            require(rgba.size == copy.size and rgba.tobytes() == copy.tobytes(), expected["entry"])
        identity = f"image-rgba8-{rgba.width}x{rgba.height}-{raw_hash(rgba.tobytes())}"
    return identity, image_facts(path), [reader.offset_x, reader.offset_y]


def existing_alias(db, key, source_sha):
    alias = db.execute("SELECT * FROM asset_alias WHERE source='OTA' AND asset_key=?", (key,)).fetchone()
    require(alias is not None and alias["raw_sha256"] == source_sha, key)
    return dict(alias)


class Build:
    def __init__(self, db):
        self.base = db
        self.rows = {}
        self.fields = {}
        self.new_media = None
        self.pinned = set()
        self.scope_paths = {name: LIB / "收录范围" / name for name in SCOPE_SHA}
        for name, path in self.scope_paths.items():
            require(sha(path) == SCOPE_SHA[name], "current scope pin changed")
            self.pinned.add(path)
        self.scene_scope = {(x["source"], x["scene"]): x for x in lines(self.scope_paths["场景.jsonl"])}
        self.site_scope = {(x["source"], x["scene"], key_json(x["site"])): x for x in lines(self.scope_paths["用点.jsonl"])}

    def select(self, source, scene, site, asset):
        scope = self.scene_scope[source, scene]
        require(scope["status"] == "selected", (source, scene, site))
        if scope["use_policy"] == "scene_uses":
            return True
        require(scope["use_policy"] == "site_only", scope)
        current = self.site_scope.get((source, scene, key_json(site)), {})
        return current.get("admit_assets") is True and ("asset_keys" not in current or asset in current["asset_keys"])

    def put(self, key, binding):
        require(key not in self.rows and "source" in binding and "scene" in binding, key)
        self.rows[key] = {"binding_key": key, **binding}
        return key

    def bind_field(self, stock, key):
        ident = stock["service"], key_json(stock["locator"])
        require(ident not in self.fields, ident)
        self.fields[ident] = {"binding_key": key, "historical_installed_path": stock["file"]}

    def put_logo(self, private_archive, raw, row):
        source_path = Path(row["asset"])
        ident, canvas, origin = render_source(source_path, raw, row)
        require(row["source_sha256"] == LOGO_SOURCE_SHA and sha(source_path) == LOGO_PNG_SHA,
                "original staff logo source")
        require(self.base.execute("SELECT 1 FROM asset_alias WHERE source='OTA' AND asset_key=?", (LOGO_KEY,)).fetchone() is None,
                "new alias already in base")
        require(self.base.execute("SELECT 1 FROM media_object WHERE object_id=? OR byte_sha256=?",
                                  (ident, LOGO_PNG_SHA)).fetchone() is None, "new logical image already in base")
        relative = Path("objects") / LOGO_PNG_SHA[:2] / (LOGO_PNG_SHA + ".png")
        self.new_media = {"object_id": ident, "relative_path": relative.as_posix(), "source_png": source_path,
                          "raw_sha256": LOGO_SOURCE_SHA, "sha256": LOGO_PNG_SHA, "image_json": canvas,
                          "origin": origin, "provenance": private_archive}
        return self.new_media

    def original_png(self, key, recipe, raw, source):
        require(source["member"] == recipe["entry"], key)
        object_row = self.base.execute("SELECT * FROM media_object WHERE byte_sha256=?",
                                       (recipe["asset_sha256"],)).fetchone()
        require(object_row is not None, key)
        path = BASE / object_row["relative_path"]
        ident, facts, origin = render_source(path, raw, recipe)
        require(sha(path) == object_row["byte_sha256"] and ident == object_row["object_id"], key)
        target = file_record(self.base, ident)
        require(key_json(json.loads(target["image_json"])) == key_json(facts), key)
        return target, facts, origin


    def ota_music_proof(self, original_payload, member, old):
        from audio_identity import audio_identity

        old_path = Path(old["asset"])
        require(raw_hash(original_payload) == old["source_sha256"] == sha(old_path), BGM_KEY)
        normal = source_use(self.base, 79718)
        replay = source_use(self.base, 84455)
        require(normal["canonical_id"] == replay["canonical_id"] and normal["asset_key"] == BGM_KEY
                and replay["asset_key"] == BGM_KEY and normal["pc"] == 10408 and replay["pc"] == 20, BGM_KEY)
        new_object = file_record(self.base, normal["canonical_id"])
        new_path = BASE / new_object["relative_path"]
        member_bytes = member["member_bytes"]
        exact_payload = original_payload[:member_bytes]
        require(exact_payload == new_path.read_bytes() and raw_hash(exact_payload) == new_object["byte_sha256"]
                and len(original_payload) - member_bytes == 14, BGM_KEY)
        native_audio, canonical_audio = audio_identity(BytesIO(exact_payload)), audio_identity(new_path)
        signal_fields = ("pcm_format", "pcm_sha256", "sample_rate", "samples", "channel_layout")
        equality = {key: native_audio[key] for key in signal_fields}
        require(equality == {key: canonical_audio[key] for key in signal_fields}, "BGM102 signal changed")
        return {"archive_member": old["entry"], "original_container_sha256": sha(old_path),
                "selected_r05_sha256": sha(new_path), "shared_decoded_signal": equality,
                "original_declared_member_bytes": member_bytes,
                "legacy_reader_tail_after_complete_ogg_eos_bytes": len(original_payload) - member_bytes,
                "ordinary_original_use_id": 79718, "gallery_replay_original_use_id": 84455,
                "playback": "one_original_op115_per_entry_state; service_field_is_reference_only"}

    def ota(self, stock_ota):
        import lpk_media
        import build_staff_plan

        staff_source = ORIGINAL / "staff-contract-r01.json"
        staff_media = ORIGINAL / "source-staff-media-r02.json"
        staff_logo = ORIGINAL / "presentation-r03/logo-original.json"
        expression_vm = ORIGINAL / "presentation-r03/original-calls.json"
        stage_plan_path = ORIGINAL / "build_staff_plan.py"
        parent_manifest = ORIGINAL / "presentation-r03/manifest.json"
        parent_manifest_sha = "c48e96d8f97458fab7bfd2179192beedf2dd64101ebe66622c9ca88190a61390"
        require(sha(parent_manifest) == parent_manifest_sha, "upstream source proof pin")
        self.pinned.update((staff_source, staff_media, staff_logo, expression_vm, stage_plan_path, parent_manifest))
        paths = read(staff_media)
        logo_raw_entry = read(staff_logo)
        recipe = read(staff_source)
        eq = {row["source"]: row for row in recipe["expressions"]}
        parent = {
            "24_5b": {"entry": coordinate("TOB_FILE", 10467), "consumer": coordinate("TOB_FILE", 10545), "parent_use_id": None,
                      "gate": recipe["story_guard"], "original_followup_tob_offset": 10673},
            "sr": {"entry": coordinate("TOB_FILE", 79), "consumer": coordinate("TOB_FILE", 157), "parent_use_id": None,
                   "gate": {"gallery_event": 22, "gallery_tab": 2, "main_named_dispatch_sob_code": 2112,
                            "resource_name": "SR", "depends_on_gallery_selection": True}, "original_followup_tob_offset": 265},
        }
        require(recipe["story_guard"]["guard"] == 10308 and recipe["story_guard"]["g0_26_default"] == 0
                and recipe["story_guard"]["previously_completed_jump"] == 10698, "OTASR first entry")
        for scene, particulars in parent.items():
            source_expr = eq[scene]
            first, second = source_expr["calls"]
            require(source_expr["standalone"] == particulars["entry"]["offset"]
                    and second["opcode_file_offset"] == particulars["consumer"]["offset"]
                    and source_expr["next_record"] == particulars["original_followup_tob_offset"]
                    and second["func_lib_code"] == 19772 and second["arguments"] == [1500, "SYS/SR.DAT"]
                    and self.select("OTA", scene, particulars["entry"]["offset"], DAT_KEY), particulars)
            particulars.update({"source_script_sha256": source_expr["source_sha256"],
                                "graphics_helper_func_lib_code": first["func_lib_code"],
                                "recipe_loader_func_lib_code": second["func_lib_code"],
                                "writes_g0_26_after_helper": source_expr["write_g0_26_after_helper"]})
        with ExitStack() as stack:
            sys_archive = Path(logo_raw_entry["archive"])
            require(sys_archive == Path(paths["credit_images"]["archive"]) == Path(recipe["archive"]["path"]), sys_archive)
            handle = archive_handle(sys_archive, stack)
            source_dat, sr_dat_provenance = read_original(sys_archive, handle, "sr.dat")
            require(len(source_dat) == 7352 and raw_hash(source_dat) == DAT_SHA, "original staff byte stream")
            ref_dat_use = source_use(self.base, 84481)
            require(ref_dat_use["asset_key"] == DAT_KEY and ref_dat_use["selection_status"] == "selected_source_data", DAT_KEY)
            data_object = file_record(self.base, ref_dat_use["canonical_id"])
            require((BASE / data_object["relative_path"]).read_bytes() == source_dat, "r05 DAT actual file")
            source_calls = dat_lines(source_dat)
            original_layout = build_staff_plan.build()
            require(raw_hash(Path(build_staff_plan.DATA).read_bytes()) == DAT_SHA, "existing planner decoder input")
            require((len(original_layout["rows"]), sum(original_layout["commands"].values())) == (157, 264), "original layout")
            require(original_layout["rows"][156]["line"] == 346 and original_layout["rows"][156]["kind"] == "gtext",
                    "SR_LOGO original row")
            gfx = {}
            for item, receipt in zip(source_calls, paths["credit_images"]["entries"] + logo_raw_entry["entries"], strict=True):
                key = item["asset_key"]
                raw, member = read_original(sys_archive, handle, item["member"])
                if key == LOGO_KEY:
                    artwork = self.put_logo(member, raw, receipt)
                    target_id, facts, origin = artwork["object_id"], artwork["image_json"], artwork["origin"]
                else:
                    existing_alias(self.base, key, receipt["source_sha256"])
                    artwork, facts, origin = self.original_png(key, receipt, raw, member)
                    target_id = artwork["object_id"]
                placement = (original_layout["rows"][156] if item["command"] == "gtext"
                             else next(g for g in original_layout["groups"] if g["line"] == item["line"]))
                gfx[key] = {
                    "canonical_id": target_id, "geometry": {"native_size": list(facts["size"]), "elg_origin": origin,
                        "record_layout": {k: v for k, v in placement.items() if k != "asset"},
                        "coordinates": "argument coordinates plus original SR.DAT layout; ELG sheet origin as provenance"},
                    "original_provenance": {**member, "raw_sha256": raw_hash(raw)},
                    "source_dat_row": item, "origin_object_path": artwork["relative_path"],
                }
            bg1, = paths["background"]["entries"]
            pic_archive = Path(paths["background"]["archive"])
            original_pic, picture = read_original(pic_archive, archive_handle(pic_archive, stack), bg1["entry"])
            other_bg_key = self.base.execute("SELECT raw_sha256 FROM asset_alias WHERE source='OTA' AND asset_key=?",
                                             (BG_KEY,)).fetchone()[0]
            bg_alias = existing_alias(self.base, BG_KEY, other_bg_key)
            bg_source_info = json.loads(bg_alias["original_asset_json"])["locator"]
            indexed_pic_archive = Path(bg_source_info["archive"])
            alt_pic, alt_picture = read_original(indexed_pic_archive, archive_handle(indexed_pic_archive, stack),
                                                 bg_source_info["entry"])
            require(original_pic == alt_pic and raw_hash(original_pic) == bg1["source_sha256"]
                    and picture["member_bytes"] == alt_picture["member_bytes"]
                    and len(original_pic) - picture["member_bytes"] == 5, BG_KEY)
            exact_pic = original_pic[:picture["member_bytes"]]
            background, bg_facts, bg_origin = self.original_png(BG_KEY, {**bg1, "source_sha256": other_bg_key},
                                                               exact_pic, alt_picture)
            a1, = paths["sound"]["entries"]
            sound_archive = Path(paths["sound"]["archive"])
            original_audio, audio_member = read_original(sound_archive, archive_handle(sound_archive, stack), a1["entry"])
            music_proof = self.ota_music_proof(original_audio, audio_member, a1)

        service_id = "ota-story-credits"
        ord_field = {}
        for scene, relation in parent.items():
            offset = relation["entry"]["offset"]
            service = service_id if scene == "24_5b" else "ota-gallery-credits-replay"
            common = {"source": "OTA", "scene": scene, "service": service,
                      "original_parent": relation, "scope": "scene_uses"}
            use = ref_dat_use if scene == "sr" else None
            data_key = f"service:OTA:{scene}:{offset}:sr.dat:load"
            self.put(data_key, {**common, "site": relation["consumer"], "asset_key": DAT_KEY,
                               "original_use_id": use["use_id"] if use else None,
                               "original_call_id": use["call_id"] if use else None, "canonical_id": data_object["object_id"],
                               "status": "selected_source_data", "dispatch_mode": "parse_original_cp932_recipe",
                               "original_request_and_gate": {**relation, "input": sr_dat_provenance, "sha256": DAT_SHA}})
            for i, entry in enumerate(source_calls):
                asset_key = entry["asset_key"]
                call_key = f"service:OTA:{scene}:{offset}:sr.dat:L{entry['line']}:{entry['command']}"
                part = gfx[asset_key]
                use = source_use(self.base, 84457+i) if scene == "sr" and i < 24 else None
                if use:
                    require(use["asset_key"] == asset_key and use["scene"] == "sr"
                            and use["canonical_id"] == part["canonical_id"], use)
                self.put(call_key, {**common, "site": coordinate("SR_DAT_LINE", entry["line"]), "asset_key": asset_key,
                                   "original_use_id": use["use_id"] if use else None,
                                   "original_call_id": use["call_id"] if use else None,
                                   "canonical_id": part["canonical_id"], "status": "selected_original",
                                   "dispatch_mode": "recipe_row_only", "geometry": part["geometry"],
                                   "original_request_and_gate": {"original_parent": relation, "recipe_sha256": DAT_SHA,
                                       "native_recipe_line": part["source_dat_row"], "original_member": part["original_provenance"]}})
                if scene == "24_5b":
                    locator = ["rows", 156, "file"] if entry["command"] == "gtext" else ["groups", i, "file"]
                    ord_field[tuple(locator)] = (call_key, part["origin_object_path"])
            for role, number in (("bgm", 79718 if scene == "24_5b" else 84455),
                                 ("background", 79719 if scene == "24_5b" else 84456)):
                direct = source_use(self.base, number)
                key = f"service:OTA:{scene}:{offset}:{role}:existing"
                binding = source_fields(direct)
                require(direct["scope_status"] == "selected" and direct["scene"] == scene
                        and self.select("OTA", scene, binding["site"], binding["asset_key"]), key)
                binding["original_request_and_gate"] = {"original_parent": relation, "original_request": binding["original_request_and_gate"]}
                if role == "background":
                    require(direct["canonical_id"] == background["object_id"] and direct["asset_key"] == BG_KEY, direct["asset_key"])
                self.put(key, {**common, **binding,
                               "dispatch_mode": "reuse_existing_original_audio_request_no_new_play" if role == "bgm"
                               else "reuse_prepared_original_background",
                               "may_dispatch_original_audio": False})
                if scene == "24_5b":
                    ord_field[(role,)] = (key, file_record(self.base, direct["canonical_id"])["relative_path"])
        require(len(ord_field) == len(stock_ota) == 27, "ordinary staff field count")
        for stock in stock_ota:
            locator = stock["locator"]
            require(locator[:2] == ["24_5b", "original_program"], locator)
            key, current_rel = ord_field[tuple(locator[2:])]
            actual = INSTALL / stock["file"].removeprefix("res://")
            require(sha(actual) == actual.stem, actual)
            if locator[-1] == "bgm":
                require(actual.stem == music_proof["original_container_sha256"], actual)
            else:
                require(actual.stem == Path(current_rel).stem, locator)
            self.bind_field(stock, key)
        return {"ordinary_fields": len(stock_ota), "ordinary_and_replay_recipe_image_rows": 50,
                "ota_original_recipe_sha256": DAT_SHA, "source_row_count": len(original_layout["rows"]),
                "source_command_count": sum(original_layout["commands"].values()),
                "source_media_group_count": len(original_layout["groups"]),
                "last_row_source": source_calls[-1], "source_replay_parent": parent["sr"],
                "bg72_source_pixel_equivalence": {"legacy_source_read_sha256": raw_hash(original_pic),
                    "r05_indexed_original_member_sha256": raw_hash(exact_pic), "rgba8_sha256": bg_facts["rgba8_sha256"],
                    "legacy_reader_tail_beyond_original_member_bytes": len(original_pic) - picture["member_bytes"],
                    "image_origin": bg_origin, "r05_object_id": background["object_id"]},
                "candidate_audio_transfer": music_proof}


    def ot_parents(self):
        results = {}
        expected = [("s00_00.sob", 668, "op.sob")]
        expected += [(scene, pc, f"sr_{n:02d}.sob") for n, (scene, pc) in enumerate(OT_CREDIT_PARENTS)]
        for scene, pc, child in expected:
            p = SCRIPT / "OT/各场" / f"{scene.removesuffix('.sob')}.json"
            self.pinned.add(p)
            src = read(p)
            call, = (x for x in src["calls"] if x["pc"] == pc)
            request = child.removesuffix(".sob").casefold()
            require(call["function"] == "H0" and any(isinstance(x, dict) and x.get("literal", "").casefold() == request
                                                   for x in call["stack_top_first"]), (scene, pc, child))
            control = {"source": "OT", "scene": scene, "site": coordinate("SOB_CODE", pc),
                       "native": "H0", "named_child": child, "parent_source_sha256": src["source_sha256"],
                       "gate": "original_parent_vm_reached_actual_named_call"}
            if child == "op.sob":
                control["fresh_g905_value"] = 0
            results[child] = control
        return results

    def np_ending_parent(self):
        file = SCRIPT / "NP/np-r02/各场/a06_c0.json"
        self.pinned.add(file)
        src = read(file)
        original, = (x for x in src["sites"] if x["site"]["CODE"] == 1640)
        require(original["continuation"]["target_member"].casefold() == "end_oretuba"
                and original["site"]["FILE"] == 1704, file)
        return {"source": "NP", "scene": src["scene"], "site": original["site"],
                "operation": original["operation"], "gate": original["cursor_condition"],
                "continuation": original["continuation"]}

    def carry(self, manifest, stock_map):
        p = MAPPING / "services-admitted/service-admission.jsonl"
        summary_path = MAPPING / "services-admitted/summary.json"
        old_verification = MAPPING / "services-admitted/headless-service-readback.json"
        self.pinned.update((p, summary_path, old_verification))
        summary = read(summary_path)
        admitted = list(lines(p))
        require(len(admitted) == summary["media_file_references"] == 275 and len({x["object_path"] for x in admitted}) == 187, p)
        starts = self.ot_parents()
        np = self.np_ending_parent()
        for item in admitted:
            service, scene = item["service"], item["scene"]
            qualifier = [scene] if service in {"ot-credits", "np-asuka-ending"} else []
            locator = qualifier + item["locator"]
            old = stock_map[service, key_json(locator)]
            require(item["installed_path"] == old["file"] == locate(manifest[service], locator), item)
            candidate = self.base.execute("SELECT * FROM asset_call WHERE call_id=?", (item["call_id"],)).fetchone()
            require(candidate is not None and candidate["canonical_id"] == item["canonical_id"]
                    and candidate["source"] == item["source"] and candidate["scene"] == scene
                    and candidate["use_id"] == item["use_id"] and candidate["asset_key"] == item["asset_key"]
                    and candidate["scope_status"] == "selected"
                    and self.select(item["source"], scene, item["site"], item["asset_key"]), item)
            descriptor = file_record(self.base, candidate["canonical_id"])
            require((descriptor["relative_path"], descriptor["byte_sha256"]) ==
                    (item["object_path"], item["object_sha256"]), item)
            if service.startswith("ot-"):
                parent = starts[scene]
            elif service == "np-asuka-ending":
                parent = np
            else:
                require(service == "otr-04b-reconcile" and candidate["source"] == "OT", item)
                parent = {"product_shared_handoff": True, "preceding_source_path": "OTR 04B1 selected shared exit",
                          "actual_material_source": "OT", "scene": scene,
                          "gate": "existing reviewed shared handoff; selected OT cursor and exact original use"}
            key = "existing-service:" + raw_hash(key_json([service, locator]).encode())[:32]
            native = source_fields(candidate)
            native["original_request_and_gate"] = {"original_parent": parent,
                                                   "original_request": native["original_request_and_gate"]}
            self.put(key, {**native, "service": service, "original_parent": parent,
                           "dispatch_mode": "reuse_fixed_service_projection"})
            self.bind_field(old, key)
        return len(admitted)

    def otr_limits(self, manifest, stock_map):
        results = []
        for service, (scene, original_ids) in OTR_SITE_ONLY.items():
            original_scene = SCRIPT / "OTR/场景" / (scene + ".json")
            self.pinned.add(original_scene)
            src = read(original_scene)
            require(src["scope"]["use_policy"] == "site_only" and
                    self.scene_scope[("OTR", scene)]["use_policy"] == "site_only", scene)
            old = manifest[service][scene]
            for role, code, use in zip(("intro", "loop", "file"), ("bgm", "bgm", "background"), original_ids, strict=True):
                where = [scene, code, role]
                field = stock_map[service, key_json(where)]
                row = source_use(self.base, use)
                native = source_fields(row)
                site = native["site"]
                require(row["source"] == "OTR" and row["scene"] == scene and
                        row["selection_status"] == row["scope_status"] == "candidate" and row["canonical_id"] is None
                        and not self.select("OTR", scene, site, row["asset_key"]), row)
                require(site == f"{scene}@{old[code]['site']}" and locate(manifest[service], where) == field["file"], where)
                require(not any(call["coordinate"]["site"] == site for call in src["calls"]), scene)
                key = f"limited-otr:{use}"
                self.put(key, {**native, "service": service, "status": "outside_site_admission", "canonical_id": None,
                               "dispatch_mode": "no_file_for_unadmitted_original_use",
                               "original_parent": {"source": "OTR", "scene": scene, "use_policy": "site_only",
                                                   "scope_admit_assets": False, "stock_requires_fresh": old["requires_fresh"]}})
                self.bind_field(field, key)
                results.append({"service": service, "locator": where, "use_id": use, "site": site, "asset_key": row["asset_key"]})
        require(len(results) == 6, results)
        return results

    def persist(self, path, candidate):
        db = sqlite3.connect(path)
        with closing(db), db:
            db.execute("PRAGMA foreign_keys=ON")
            for table in ("media_object", "canonical_asset", "asset_part", "asset_alias", "object_provenance"):
                schema, = self.base.execute("SELECT sql FROM sqlite_master WHERE name=?", (table,)).fetchone()
                db.execute(schema)
            db.executescript("""
                CREATE TABLE service_binding(
                    binding_key TEXT PRIMARY KEY,
                    service TEXT NOT NULL,
                    source TEXT NOT NULL,
                    scene TEXT NOT NULL,
                    canonical_id TEXT,
                    payload_json TEXT NOT NULL
                ) WITHOUT ROWID;
                CREATE TABLE service_field(
                    service TEXT NOT NULL,
                    locator_json TEXT NOT NULL,
                    binding_key TEXT NOT NULL REFERENCES service_binding(binding_key),
                    historical_installed_path TEXT NOT NULL,
                    PRIMARY KEY(service,locator_json)
                ) WITHOUT ROWID;
            """)
            db.executemany("INSERT INTO service_binding VALUES(?,?,?,?,?,?)", [
                (key, row["service"], row["source"], row["scene"], row["canonical_id"], key_json(row))
                for key, row in sorted(self.rows.items())
            ])
            db.executemany("INSERT INTO service_field VALUES(?,?,?,?)", [
                (service, locator, r["binding_key"], r["historical_installed_path"])
                for (service, locator), r in sorted(self.fields.items())
            ])
            data = self.new_media
            source = data["source_png"]
            uid = data["object_id"]
            size = source.stat().st_size
            obj = (uid, "image", "png", data["relative_path"], data["sha256"], size, key_json(data["image_json"]))
            db.execute("INSERT INTO media_object VALUES(?,?,?,?,?,?,?)", obj)
            db.execute("INSERT INTO canonical_asset VALUES(?,?,?,?)", (uid, "image", "file", "{}"))
            db.execute("INSERT INTO asset_part VALUES(?,?,?)", (uid, "main", uid))
            origin = {"key": LOGO_KEY, **data["provenance"], "sha256": data["raw_sha256"], "canvas": data["image_json"]["size"],
                      "elg_origin": data["origin"], "rgba8_sha256": data["image_json"]["rgba8_sha256"]}
            alias_file = {"path": data["relative_path"], "sha256": data["sha256"], "bytes": size,
                          "representation": "original_archive_decoded_rgba8_lossless"}
            db.execute("INSERT INTO asset_alias VALUES(?,?,?,?,?,?,?)",
                       ("OTA", LOGO_KEY, "image", uid, data["raw_sha256"], key_json(origin), key_json(alias_file)))
            db.execute("INSERT INTO object_provenance VALUES(?,?,?)", (uid, rel(source), data["sha256"]))
            require(db.execute("PRAGMA foreign_key_check").fetchall() == [], "candidate DB referential integrity")
            require(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "candidate DB integrity")
        local = candidate / data["relative_path"]
        if not local.is_file():
            local.parent.mkdir(parents=True, exist_ok=True)
            os.link(source, local)
        require(os.path.samefile(source, local) and sha(local) == data["sha256"], local)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE,
                        help="an empty build destination or the initial candidate directory")
    output = parser.parse_args().output.resolve()
    sys.path[:0] = [str(PROJECT / "资源组/工具"), str(TOOLS), str(HERE.parent),
                    str(ORIGINAL), str(PROJECT / "编程组/统一素材索引"), str(PYAV)]
    import lpk_media

    lpk_media.KEYS = str(TOOLS / "LPK-Keys.json")
    target = output / "service-catalog.sqlite3"
    pending = output / ".service-catalog.pending.sqlite3"
    require(not target.exists() and not pending.exists(), "new candidate path required")
    require(sha(BASE / "catalog.sqlite3") == BASE_SHA, "r05 candidate catalog pin")
    source = INSTALL / "presentation-services.json"
    stock = MAPPING / "extended-r01/build16-service-files.jsonl"
    summary = read(MAPPING / "services-admitted/summary.json")
    require(sha(source) == summary["input_sha256"]["presentation-services.json"], "installed service table changed")
    manifest = read(source)["services"]
    stock_fields = list(lines(stock))
    for item in stock_fields:
        require(locate(manifest[item["service"]], item["locator"]) == item["file"], item)
    stock_map = {(item["service"], key_json(item["locator"])): item for item in stock_fields}
    require(len(stock_map) == 308, "installed service field denominator")
    with closing(sqlite3.connect(readonly(BASE / "catalog.sqlite3"), uri=True)) as base:
        base.row_factory = sqlite3.Row
        build = Build(base)
        build.pinned.update((source, stock))
        ota = build.ota([x for x in stock_fields if x["service"] == "ota-story-credits"])
        carried = build.carry(manifest, stock_map)
        omitted = build.otr_limits(manifest, stock_map)
        require(len(build.fields) == 308 and build.fields.keys() == stock_map.keys(), "service classification partition")
        build.persist(pending, output)
    pending.rename(target)
    write(output / "source-receipt.json", {
        "schema": "wingless-r06-services-source-receipt/1",
        "r05_catalog_sha256": BASE_SHA, "input_pins": {rel(p): sha(p) for p in sorted(build.pinned)},
        "build16_fields": 308, "existing_admitted_reused": carried, "newly_bound_ordinary_ota_fields": 27,
        "limited_otr_fields_not_admitted": omitted, "resolved_build16_fields": 302, "scope_records_changed": 0,
        "ota": ota, "one_new_logical_object": {k: (rel(value) if isinstance(value, Path) else value)
                                             for k, value in build.new_media.items()},
        "media_file_payload_copied_bytes": 0, "service_binding_rows": len(build.rows),
    })
    print("308 fields, 302 admitted files, 6 restricted OTR, 1 new logical hardlinked object")


if __name__ == "__main__":
    main()

