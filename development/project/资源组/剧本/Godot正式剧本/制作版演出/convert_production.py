"""Project the deployed user-authored scene literals into bounded Godot fallbacks."""
from bisect import bisect_left
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import struct


OUTPUT = Path(__file__).resolve().parent
SCRIPTS = OUTPUT.parents[1]
RESOURCES = SCRIPTS.parent
PROJECT = RESOURCES.parent
WORKSPACE = PROJECT.parents[1]
GAME = WORKSPACE / "成品/我们没有翅膀——格雷塔迦露德与柳木原/game"
SCOPE = RESOURCES / "游戏资源库/收录范围"
SOURCES = ("OT", "OTA", "OTV", "OTR", "NP")
VERSION = "20261127-G08/production-presentation-r01"
CANVAS = [1920, 1080]
PRIORITY = "production_fallback"
MAX_SIZE = 2_097_152
TOKEN = re.compile(
    r'(?P<space>\s+)|(?P<comment>//[^\r\n]*)|(?P<dict>%\[)|'
    r'(?P<string>"(?:[^"\\\x00-\x1f]|\\["\\nrt])*")|'
    r'(?P<number>-?[0-9]+)|(?P<name>[A-Za-z_][A-Za-z_0-9]*)|(?P<symbol>[][,=:;])'
)
ASSET_PATH = re.compile(r"story_assets/([a-z0-9]+)__([A-Za-z0-9_.-]+)\.(png|jpg|ogg)\Z")
KINDS = {
    "background": ("bg", "image", {"jpg", "png"}), "sprite": ("chr", "image", {"png"}),
    "bgm": ("bgm", "audio", {"ogg"}), "se": ("se", "audio", {"ogg"}), "voice": ("vo", "audio", {"ogg"}),
}


class LiteralError(ValueError):
    """The product file is outside the permitted single-assignment grammar."""


class SceneLiteral:
    def __init__(self, text):
        self.text = text
        self.offset = 0
        self.current = None
        self.advance()

    def advance(self):
        while self.offset < len(self.text):
            token = TOKEN.match(self.text, self.offset)
            if token is None:
                raise LiteralError(f"unrecognized token at character {self.offset}")
            self.offset = token.end()
            if token.lastgroup not in {"space", "comment"}:
                self.current = (token.lastgroup, token.group())
                return
        self.current = ("eof", "")

    def take(self, raw):
        if self.current[1] != raw or self.current[0] in {"eof", "string"}:
            raise LiteralError(f"expected {raw!r}, found {self.current!r}")
        self.advance()

    def parse(self):
        self.take("UIStoryScene")
        self.take("=")
        result = self.value(0)
        self.take(";")
        if self.current[0] != "eof" or not isinstance(result, dict):
            raise LiteralError("expected one UIStoryScene dictionary assignment")
        return result

    def value(self, depth):
        if depth > 12:
            raise LiteralError("literal exceeds expected scene nesting")
        kind, raw = self.current
        if kind == "string":
            self.advance()
            return json.loads(raw)
        if kind == "number" and len(raw) <= 11:
            self.advance()
            return int(raw)
        if raw not in {"[", "%["}:
            raise LiteralError(f"unsupported value {self.current!r}")
        self.take(raw)
        result = {} if raw == "%[" else []
        if self.current[1] != "]":
            while True:
                if isinstance(result, dict):
                    key_type, key = self.current
                    if key_type != "name" or key in result:
                        raise LiteralError(f"invalid or duplicate dictionary key {key}")
                    self.advance()
                    self.take(":")
                    result[key] = self.value(depth + 1)
                else:
                    result.append(self.value(depth + 1))
                if self.current[1] != ",":
                    break
                self.take(",")
        self.take("]")
        return result


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_scene(path):
    data = path.read_bytes()
    if len(data) > MAX_SIZE:
        raise LiteralError(f"{path.name} exceeds maximum scene size")
    parsed = SceneLiteral(data.decode("utf-8-sig")).parse()
    if path.stem != "scene_" + parsed.get("id", ""):
        raise LiteralError(f"{path.name} does not declare its own scene id")
    return parsed, sha(data)


def read_jsonl(path):
    with path.open(encoding="utf-8-sig") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def locator(path):
    return path.relative_to(WORKSPACE).as_posix()


def scope_script(source, scene):
    if source == "OT":
        return scene[:-4] if scene.lower().endswith(".sob") else None
    if source == "OTR":
        return scene[:-4] if scene.lower().endswith(".tob") else None
    if source == "NP":
        prefix = "np-v101-bgi1539:data01100.arc:"
        return scene.removeprefix(prefix) if scene.startswith(prefix) else None
    return scene


def story_line(line):
    return tuple((line.get(field) or "").replace("\r", "") for field in ("kind", "speaker", "cn"))


def literal_line(line):
    return tuple(line[field] for field in ("k", "sp", "tx"))


def align(legacy, product):
    authority = {row["seq"]: row for row in legacy["lines"]}
    if len(authority) != len(legacy["lines"]):
        raise ValueError(f"duplicate legacy seq in {legacy['scene_id']}")
    actual = {}
    for row in product["lines"]:
        sq = row["sq"]
        if type(sq) is not int or sq in actual or (actual and sq <= next(reversed(actual))):
            raise ValueError(f"duplicate or unordered product seq in {legacy['scene_id']}")
        actual[sq] = row
    exact = {sq for sq, row in actual.items() if sq in authority and story_line(authority[sq]) == literal_line(row)}
    return actual, authority, exact


def media_identifier(path, role):
    match = ASSET_PATH.fullmatch(path)
    prefix, _, extensions = KINDS[role]
    if not match or match[1] != prefix or match[3] not in extensions:
        raise ValueError(f"unsupported product media reference for {role}: {path!r}")
    return f"legacy_game:{path}"


def image_canvas(data, extension):
    if extension == "png":
        if data[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
            raise ValueError("invalid PNG header")
        return list(struct.unpack(">II", data[16:24]))
    if not data.startswith(b"\xff\xd8"):
        raise ValueError("invalid JPEG header")
    # The production JPEGs store their image size in a SOF segment before the first scan.
    pos = 2
    markers = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
    while pos + 8 <= len(data) and data[pos] == 0xFF:
        pos += 1
        marker = data[pos]
        if marker == 0xFF:
            continue
        length = int.from_bytes(data[pos+1:pos+3], "big")
        if marker in markers and length >= 8:
            h, w = struct.unpack(">HH", data[pos+4:pos+8])
            return [w, h]
        if marker in {0xDA, 0xD9} or length < 2 or pos + 1 + length > len(data):
            break
        pos += 1 + length
    raise ValueError("JPEG size not found before first scan")


def inspect_media(item):
    rel, role = item
    kind = KINDS[role][1]
    lexical = GAME / rel
    path = lexical.resolve(strict=True)
    if path != lexical or not path.is_relative_to(GAME / "story_assets") or not path.is_file():
        raise ValueError(f"asset resolves outside its bounded product path: {rel}")
    data = path.read_bytes()
    ext = path.suffix[1:]
    output = {"product_asset": media_identifier(rel, role), "path": rel, "path_root": "legacy_game",
              "kind": kind, "media_format": ext, "role": role, "bytes": len(data), "sha256": sha(data),
              "origin": "legacy_production"}
    if kind == "image":
        size = image_canvas(data, ext)
        if min(size) <= 0:
            raise ValueError(f"invalid image canvas: {rel}")
        output["pixel_size"] = size
    elif not data.startswith(b"OggS") or b"\x01vorbis" not in data[:400]:
        raise ValueError(f"product audio must be verified Ogg/Vorbis: {rel}")
    else:
        output["codec"] = "vorbis"
    return output


class Projection:
    def __init__(self):
        self.events = []
        self.line_media = []
        self.rooms = []
        self.unbound = []
        self.asset_refs = {}
        self.media_uses = Counter()
        self.inputs = {}
        self.statistics = Counter()

    def add_input(self, path):
        self.inputs[locator(path)] = sha(path.read_bytes())

    def media(self, raw, role):
        product_asset = media_identifier(raw, role)
        if self.asset_refs.setdefault(raw, role) != role:
            raise ValueError(f"inconsistent role for {raw}")
        self.media_uses[product_asset] += 1
        return {"product_asset": product_asset}

    def skipped(self, source, scene, product, site, seq, reason):
        self.unbound.append({"source": source, "scene": scene, "product_scene": product,
                             "site": site, "product_seq": seq, "reason": reason})

    def scene(self, scope, legacy, path):
        source, scene = scope["source"], scope["scene"]
        product, fingerprint = read_scene(path)
        if product["src"] != source.lower() or product["id"] != legacy["scene_id"]:
            raise ValueError(f"source identity mismatch: {path}")
        sid = product["id"]
        product_lines, legacy_lines, exact = align(legacy, product)
        order = defaultdict(int)
        start_events = len(self.events)
        start_voice = len(self.line_media)
        slices = sorted(product_lines)
        story_path = "story/" + path.name

        def anchor(seq, site, *, exact_sequence=False):
            index = bisect_left(slices, seq)
            hit = slices[index] if index < len(slices) else None
            if hit not in exact or (exact_sequence and hit != seq):
                self.skipped(source, scene, sid, site, seq, "no_exact_product_to_legacy_line")
                return None
            return hit

        def event(seq, site, command, args, domain, media=None):
            hit = anchor(seq, site)
            if hit is None:
                return
            origin = {"system": "legacy_production", "locator": story_path, "site": site}
            step = {"id": f"g08:{sid}:{site}", "kind": "action", "origin": origin, "command": command,
                    "args": args, "wait": "none", "priority": PRIORITY, "fallback_domain": domain}
            if media:
                step["media"] = self.media(*media)
            self.events.append({"source": source, "scene": scene, "priority": PRIORITY,
                                "anchor": {"legacy_seq": hit, "position": "before", "order": order[hit]},
                                "step": step, "product_seq": seq})
            order[hit] += 1

        def bg(seq, site, asset, w, h, *, blank=False):
            event(seq, site, "stage.background",
                  {"canvas": CANVAS, "asset_size": [w, h], "fit": "contain",
                   "if_background_blank": blank, "keep_across_scenes": True},
                  "background", (asset, "background"))

        preferred = next(((i, b) for i, b in enumerate(product["bg"])
                          if not re.search(r"__ec[0-9]", b["a"], re.I)), None)
        if preferred:
            i, b = preferred
            bg(0, f"bg[{i}]", b["a"], b["w"], b["h"], blank=True)
        elif product["bg"]:
            self.skipped(source, scene, sid, "bg", 0, "only_title_cards_in_background_list")

        if product["bgmCue"]:
            for i, row in enumerate(product["bgmCue"]):
                seq, event_type = row["seq"], row["ev"]
                site = f"bgmCue[{i}]"
                if event_type == "play" and row["t"]:
                    event(seq, site, "audio.bgm_play",
                          {"basis": "deployed_cue", "loop": True, "restart_same": False}, "bgm", (row["t"], "bgm"))
                elif event_type == "stop":
                    event(seq, site, "audio.bgm_stop", {"basis": "deployed_cue"}, "bgm")
                else:
                    self.skipped(source, scene, sid, site, seq, "unhandled_music_cue")
        elif product["bgm"]:
            event(0, "bgm[0]", "audio.bgm_play",
                  {"basis": "deployed_scene_default", "legacy_basis": product["bgmLev"],
                   "loop": True, "restart_same": False},
                  "bgm", (product["bgm"][0], "bgm"))

        for i, row in enumerate(product["stage"]):
            seq, op, slot = row["seq"], row["op"], row["slot"]
            site = f"stage[{i}]"
            if op == "bg" and row["t"]:
                bg(seq, site, row["t"], row["w"], row["h"])
            elif op in {"chr_add", "chr_expr"} and slot >= 0 and row["t"]:
                event(seq, site, "stage.sprite_show",
                      {"slot": slot, "family": row["fam"], "rect": [row[k] for k in ("x", "y", "w", "h")],
                       "z": row["z"], "canvas": CANVAS, "operation": op},
                      "sprite", (row["t"], "sprite"))
            elif op == "chr_remove":
                event(seq, site, "stage.sprite_remove",
                      {"slot": slot, "all": slot < 0, "duration_ms": row.get("dur", 0) if slot >= 0 else 0,
                       "direction": row.get("dir")}, "sprite")
            elif op in {"chr_move", "chr_place"} and slot >= 0:
                event(seq, site, "stage.sprite_move" if op == "chr_move" else "stage.sprite_place",
                      {"slot": slot, "position": [row["x"], row["y"]], "canvas": CANVAS,
                       "duration_ms": 300 if op == "chr_move" else 0}, "sprite")
            elif op == "chr_z" and slot >= 0:
                event(seq, site, "stage.sprite_z", {"slot": slot, "z": row["z"]}, "sprite")
            elif op == "se":
                if row["t"]:
                    event(seq, site, "audio.se_play", {"suppress_on_skip": True}, "se", (row["t"], "se"))
                else:
                    event(seq, site, "audio.se_stop", {"all": True}, "se")
            elif op == "fade" and row.get("dir") in {"in", "out"} and 0 <= row.get("dur", 0) <= 60000:
                duration = max(1, row.get("dur", 0))
                first = max(1, duration // 2)
                fade_in = row["dir"] == "in"
                event(seq, site, "stage.fade",
                      {"direction": row["dir"], "declared_duration_ms": row.get("dur", 0),
                       "duration_ms": duration, "suppress_on_skip": True,
                       "mode": "reveal" if fade_in else "black_pulse",
                       "phase_ms": [duration] if fade_in else [first, max(1, duration - first)]}, "fade")
            else:
                self.skipped(source, scene, sid, site, seq, f"unhandled_stage_operation:{op}")

        for i, (seq, line) in enumerate(product_lines.items()):
            if not line["vo"]:
                continue
            site = f"lines[{i}].vo"
            hit = anchor(seq, site, exact_sequence=True)
            if hit is None:
                continue
            audio = legacy_lines[hit].get("audio") or []
            if not audio or line["vo"].casefold() != ("story_assets/vo__" +
                    PurePosixPath(audio[0].replace("\\", "/")).name).casefold():
                self.skipped(source, scene, sid, site, seq, "line_voice_not_confirmed_by_legacy_media_field")
                continue
            self.line_media.append({"source": source, "scene": scene, "legacy_seq": hit, "priority": PRIORITY,
                                    "voice": self.media(line["vo"], "voice"),
                                    "origin": {"system": "legacy_production", "locator": story_path, "site": site}})
        self.rooms.append({"source": source, "scene": scene, "legacy_scene": sid, "legacy_script": legacy["script"],
                           "use_policy": scope["use_policy"], "status": "projected", "product_locator": story_path,
                           "product_sha256": fingerprint, "product_lines": len(product_lines),
                           "legacy_lines": len(legacy_lines), "exact_line_anchors": len(exact),
                           "events": len(self.events) - start_events, "line_voice": len(self.line_media) - start_voice})

    def collect(self):
        scope_path = SCOPE / "场景.jsonl"
        self.add_input(scope_path)
        self.add_input(SCOPE / "用点.jsonl")
        for filename in ("ui_story.tjs", "ui_staging.tjs"):
            self.add_input(GAME / filename)
        self.add_input(PROJECT / "编程组/工具/build_story.py")
        scope = read_jsonl(scope_path)
        for source in SOURCES:
            source_path = SCRIPTS / f"scene_{source.lower()}.jsonl"
            self.add_input(source_path)
            legacy = {}
            for row in read_jsonl(source_path):
                key = row["script"].casefold()
                if row["source"].upper() != source or key in legacy:
                    raise ValueError(f"unexpected script identity for {source}: {key}")
                legacy[key] = row
            for row in scope:
                if row["source"] != source:
                    continue
                self.statistics[f"scope_{row['status']}"] += 1
                if row["status"] != "selected":
                    continue
                name = scope_script(source, row["scene"])
                exact = legacy.get(name.casefold()) if name is not None else None
                if row["use_policy"] != "scene_uses" or exact is None:
                    self.rooms.append({"source": source, "scene": row["scene"], "use_policy": row["use_policy"],
                                       "original_scene_role": row["details"].get("source_role"),
                                       "status": "site_only_requires_native_site" if row["use_policy"] == "site_only"
                                       else "no_legacy_text_join"})
                    continue
                path = GAME / "story" / f"scene_{exact['scene_id']}.tjs"
                if not path.is_file():
                    self.rooms.append({"source": source, "scene": row["scene"], "use_policy": row["use_policy"],
                                       "legacy_scene": exact["scene_id"], "status": "product_scene_absent"})
                    continue
                self.scene(row, exact, path)


def compact(row):
    return json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def write_rows(name, rows):
    target = OUTPUT / name
    pending = target.with_suffix(".pending")
    with pending.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(compact(row) + "\n")
    pending.replace(target)
    return sha(target.read_bytes())


def main():
    projection = Projection()
    projection.collect()
    print(f"Collected {len(projection.events)} actions and {len(projection.line_media)} line-media references.", flush=True)
    refs = sorted(projection.asset_refs.items())
    with ThreadPoolExecutor(max_workers=4) as pool:
        assets = list(pool.map(inspect_media, refs))
    by_id = {row["product_asset"]: row for row in assets}
    for row in assets:
        row["use_count"] = projection.media_uses[row["product_asset"]]
    for event in projection.events:
        step = event["step"]
        if step["command"] == "stage.background":
            asset = by_id[step["media"]["product_asset"]]
            if step["args"]["asset_size"] != asset["pixel_size"]:
                raise ValueError(f"deployed background canvas changed: {asset['path']}")
    products = {"events.jsonl": projection.events, "line_media.jsonl": projection.line_media,
                "assets.jsonl": assets, "scenes.jsonl": projection.rooms, "unbound.jsonl": projection.unbound}
    fingerprints = {name: write_rows(name, rows) for name, rows in products.items()}
    summary = {"schema": "production-presentation/1", "release": VERSION, "path_root": "legacy_game",
               "product_game_root": locator(GAME), "priority": PRIORITY, "canvas": CANVAS,
               "scope_summary": projection.statistics,
               "scenes": Counter(f"{row['source']}/{row['status']}" for row in projection.rooms),
               "events": Counter(row["step"]["command"] for row in projection.events),
               "assets": Counter(row["role"] for row in assets), "asset_bytes": sum(row["bytes"] for row in assets),
               "legacy_voice_fallbacks": len(projection.line_media),
               "unbound": Counter(row["reason"] for row in projection.unbound),
               "inputs_sha256": projection.inputs, "output_sha256": fingerprints}
    write_rows("summary.json", [summary])
    print(compact({k: summary[k] for k in ("scenes", "events", "assets", "unbound")}), flush=True)


if __name__ == "__main__":
    main()
