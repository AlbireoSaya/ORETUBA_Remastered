"""Read the installed gallery scripts as data. Never launch Godot or touch a player profile."""
from __future__ import annotations

from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct

HERE = Path(__file__).resolve().parent
Q = HERE.parent
ROOT = HERE.parents[5]
R = Q.parents[1]
TEMP = ROOT / "临时/Wingless-Assets-20261219/library"
FORMAL = ROOT / "成品/我们没有翅膀 重制版"
DATA = FORMAL / "formal_data"
CATALOG = DATA / "gallery-catalog/index.json"
RATING = DATA / "age-rating-r01.json"
PACK = FORMAL / "Wingless.pck"
PIN = "77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059"
PACK_PIN = "bd3931450894688f8fdb2d2ac0e537cfa96db8c0e788df930cca94e0706d6827"
RATING_PIN = "550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf"
ORDER = ["asuka", "kyo", "misaki", "hiyoko", "naru", "ai", "kobato"]
NAMES = {"asuka": "渡来明日香", "kyo": "山科京", "misaki": "林田美咲", "hiyoko": "玉泉日和子",
         "naru": "凤鸣", "ai": "香田亚衣", "kobato": "羽田小鸠"}
SUPPORTED = {"cg", "background", "cutin"}
SUFFIX = r"^([A-Z]+_?[0-9]+)([A-Z]{1,2})?$"
DISPLAY_SCHEMA = "wingless-gallery-display/1"
CODA = "s03_24.sob"
CONSUMERS = [
    "formal/gallery_catalog.gd", "formal/ui/gallery.gd", "gallery/gallery.gd", "formal/age_rating.gd",
    "formal/flow_guide_cg.gd", "formal/ui/h12_new_picture.gd", "formal/ot_gallery_replay_table.gd",
    "formal/ui/ending/library.gd",
]


def check(condition, details):
    if not condition:
        raise ValueError(details)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def rel(path):
    return path.relative_to(ROOT).as_posix()


def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def strictly_unique(pairs):
    result = {}
    for name, value in pairs:
        check(name not in result, ("duplicate JSON property", name))
        result[name] = value
    return result


def parse(blob):
    return json.loads(blob, object_pairs_hook=strictly_unique)


def read_consumers():
    # Index layout matches ui-r40/release/pck40.py, with reads limited to the named text scripts.
    check(digest(PACK) == PACK_PIN, "formal package changed")
    scripts = {}
    with PACK.open("rb") as fd:
        check(fd.read(4) == b"GDPC" and struct.unpack("<5IQ", fd.read(28)) == (4, 4, 7, 2, 2, 112),
              "unrecognised PCK layout")
        offset, = struct.unpack("<Q", fd.read(8))
        fd.seek(offset)
        count, = struct.unpack("<I", fd.read(4))
        for _ in range(count):
            size, = struct.unpack("<I", fd.read(4))
            check(0 < size < 4096 and size % 4 == 0, "invalid script path")
            name = fd.read(size).rstrip(b"\0").decode()
            pos, length, expected, flags = struct.unpack("<QQ16sI", fd.read(36))
            if name not in CONSUMERS:
                continue
            check(not flags and name not in scripts and pos + 112 + length <= offset, name)
            cursor = fd.tell()
            fd.seek(112 + pos)
            content = fd.read(length)
            check(hashlib.md5(content).digest() == expected, name)
            scripts[name] = content.decode()
            fd.seek(cursor)
    check(set(scripts) == set(CONSUMERS), "missing gallery scripts")
    return scripts


def group(row):
    """Mirror the installed Godot parser's floating-point dimensions in its exact group key."""
    match = re.match(SUFFIX, row["label"].upper()) if row["kind"] in SUPPORTED else None
    if not match:
        return row["id"]
    sizes = [float(d) for d in row["image"]["size"]]
    return "group:" + compact([row["kind"], match[1], row["sources"], sizes, row["routes"]])


def legal_routes(routes, kind):
    if not isinstance(routes, list):
        return False
    if kind != "cg":
        return kind in SUPPORTED and not routes
    return routes == ["other"] or bool(routes) and routes == [r for r in ORDER if r in routes]


def view(row, display):
    """Only a filter/title projection. It never replaces any source used for permissions."""
    return display["pictures"].get(row["id"], row)


def matches(row, selected):
    if selected == "all":
        return True
    if selected in {"background", "cutin"}:
        return row["kind"] == selected
    if row["kind"] not in {"cg", "recall"}:
        return False
    routes = row["routes"]
    if selected == "other":
        return not routes or "other" in routes or "common" in routes
    return selected in routes


def allowed_picture(row, active_flags, visits, cleared):
    # formal/gallery_catalog.gd::entitled. These exercises use synthetic states only.
    check(row["kind"] in SUPPORTED, row["id"])
    if cleared:
        return True
    if row["gates"]:
        return any(tuple(gate) in active_flags for gate in row["gates"])
    return any(chapter in visits for chapter in row["visits"])


class Gallery:
    def __init__(self):
        scripts = read_consumers()
        self.script_shas = {k: sha(v.encode()) for k, v in scripts.items()}
        cat = scripts["formal/gallery_catalog.gd"]
        ui = scripts["gallery/gallery.gd"]
        hook = scripts["formal/ui/gallery.gd"]
        flow = scripts["formal/flow_guide_cg.gd"]
        age = scripts["formal/age_rating.gd"]
        checks = [
            (cat, f'const SHA := "{PIN}"'), (cat, '_sha(bytes) != SHA'),
            (cat, 'picture.kind == "background" and picture.label == "BG70" and "OT:" + CODA in picture.visits'),
            (cat, 'if not row.gates.is_empty():'), (cat, 'for chapter: String in row.visits:'),
            (ui, f'const ORDER={compact(ORDER)}'), (ui, f'_suffix.compile("{SUFFIX}")'),
            (ui, 'id="group:"+JSON.stringify([row.kind,identity.get_string(1),row.sources,row.image.size,row.routes])'),
            (ui, 'if _allowed.call(row)==true:'), (ui, 'or not _favorite(item.id)'),
            (ui, 'if filter in ["background","cutin"]:return row.kind==filter'),
            (ui, 'return filter in row.routes'), (ui, 'or "other" in row.routes'),
            (hook, '_allowed_by_rating(row) and _originals.entitled('),
            (hook, 'ordinary_cg.append_array(adult_cg)'), (hook, 'result[cg_positions[index]] = ordinary_cg[index]'),
            (age, 'return _safe_gallery_entries.has(entry_id) and not gallery_entry_locked(entry_id)'),
            (flow, 'if row.kind == "cg" and expected.has(row.id):'),
            (scripts["formal/ui/h12_new_picture.gd"], 'if row.kind!="cg": continue'),
        ]
        for text, token in checks:
            check(token in text, ("consumer contract", token))
        ends = scripts["formal/ui/ending/library.gd"]
        check(parse(re.search(r"const NAMES = (\{[^}]+\})", ends)[1]) == NAMES, "character captions changed")
        self.flow_ids = set(re.findall(r'"(picture:[0-9]+x[0-9]+:[a-f0-9]{64})"', flow))
        replay = scripts["formal/ot_gallery_replay_table.gd"]
        slots = parse(re.search(r"(?m)^const TABLE := (\[.*\])", replay)[1])
        slot, = [s for s in slots if s["admitted"] and s["scene"] == CODA]
        self.coda_slot = slot
        check(digest(CATALOG) == PIN and digest(RATING) == RATING_PIN, "formal inputs changed")
        self.raw = parse(CATALOG.read_bytes())
        self.rating = parse(RATING.read_bytes())
        self.rows = self.raw["pictures"]
        self.by_id = {r["id"]: r for r in self.rows}
        self.safe = set(self.rating["all_ages_gallery_entries"])
        self.restricted = set(self.rating["gallery_entries"])
        check(self.raw["schema"] == "wingless-original-gallery/1" and self.rating["schema"] == "wingless-age-rating/1",
              "gallery schema")
        check(len(self.rows) == len(self.by_id) == 1159 and len(self.raw["recalls"]) == 26, "coverage")
        check((compact(self.raw) + "\r\n").encode() == CATALOG.read_bytes(), "catalog encoding drift")
        check(set(self.by_id) == self.safe | self.restricted and not self.safe & self.restricted, "rating partition")
        check(all(legal_routes(r["routes"], r["kind"]) for r in self.rows), "invalid source categories")
        check(self.flow_ids and all(self.by_id[k]["kind"] == "cg" for k in self.flow_ids), "flow catalog mismatch")
        self.coda_id = self.coda(self.rows)["id"]

    @staticmethod
    def coda(rows):
        picture, = [r for r in rows if r["kind"] == "background" and r["label"] == "BG70"
                    and "OT:" + CODA in r["visits"]]
        return picture

    def validate(self, reference, display):
        check(set(reference) == set(self.raw) and reference["schema"] == self.raw["schema"], "schema drift")
        check(compact(reference["recalls"]) == compact(self.raw["recalls"]), "recalls drift")
        check(set(display) == {"schema", "catalog_sha256", "pictures"} and
              display["schema"] == DISPLAY_SCHEMA and display["catalog_sha256"] == PIN, "display schema")
        check(isinstance(display["pictures"], dict), "display map")
        changed = {}
        for old, new in zip(self.rows, reference["pictures"], strict=True):
            fields = {"kind": new["kind"], "routes": new["routes"]}
            check(legal_routes(new["routes"], new["kind"]), ("invalid display", new["id"]))
            check(compact(new) == compact(old | fields), ("immutable field changed", old["id"]))
            if new != old:
                changed[old["id"]] = fields
        check(compact(display["pictures"]) == compact(changed), "display differs from reference")
        check(self.coda(reference["pictures"]) == self.by_id[self.coda_id], "BG70 drift")

    def visible(self, all_ages):
        # Retain original picture slots. Only original CGs are stably rated and reordered.
        rows = [row for row in self.rows if not all_ages or row["id"] in self.safe]
        ordered = iter(sorted((r for r in rows if r["kind"] == "cg"), key=lambda r: r["id"] in self.restricted))
        return [next(ordered) if row["kind"] == "cg" else row for row in rows]

    @staticmethod
    def profile_replay(rows, by_id, display, favorites):
        """Replay saved favourites, closed groups and mixed unlocked variants, using no save data."""
        released = {}
        before = defaultdict(list)
        for row in rows:
            before[favorites[row["id"]]].append(row)
        every_gate = sorted({tuple(g) for row in rows for g in row["gates"]})
        every_visit = sorted({v for row in rows for v in row["visits"]})
        cases = [
            ("empty", set(), set(), False),
            ("mixed", set(every_gate[::3]), set(every_visit[::5]), False),
            ("cleared", set(), set(), True),
        ]
        saved = set(list(before)[::3])
        for name, flags, visits, cleared in cases:
            visible = {r["id"] for r in rows if allowed_picture(r, flags, visits, cleared)}
            check(visible == {r["id"] for r in rows if allowed_picture(by_id[r["id"]], flags, visits, cleared)},
                  ("entitlements changed", name))
            tabs = {}
            for tab in ["all", *ORDER, "background", "cutin", "other"]:
                groups = {}
                for gid, members in before.items():
                    opened = [r for r in members if r["id"] in visible]
                    if not opened:
                        # Unopened placeholders retain their original location and no corrected title.
                        if matches(members[0], tab):
                            groups[gid] = []
                        continue
                    kept = [r["id"] for r in opened if matches(view(r, display), tab)]
                    if kept:
                        groups[gid] = kept
                expected = {r["id"] for r in rows
                            if r["id"] in visible and matches(by_id[r["id"]], tab)}
                actual = [k for bucket in groups.values() for k in bucket]
                check(len(actual) == len(expected) and set(actual) == expected, ("mixed access", name, tab))
                check(all(favorites[k] == gid for gid, ids in groups.items() for k in ids),
                      ("moved favourite", name, tab))
                favorited = {gid for gid, ids in groups.items() if ids and gid in saved}
                check(favorited == {favorites[k] for k in expected if favorites[k] in saved},
                      ("favourite-only view", name, tab))
                if tab == "all":
                    check(list(groups) == list(before), ("group order drift", name))
                tabs[tab] = {"open_variants": len(actual), "sealed_groups": sum(not vals for vals in groups.values()),
                             "saved_open_groups": len(favorited)}
            released[name] = {"granted": len(visible), "tabs": tabs}
        check(released["empty"]["granted"] == 0 and released["cleared"]["granted"] == len(rows)
              and 0 < released["mixed"]["granted"] < len(rows), "undifferentiated synthetic profiles")
        return released

    def replay(self, reference, display):
        self.validate(reference, display)
        candidate = reference["pictures"]
        by_id = {r["id"]: r for r in candidate}
        changes = display["pictures"]
        favorite_keys = {row["id"]: group(row) for row in self.rows}
        old_groups = defaultdict(list)
        for row in self.rows:
            old_groups[favorite_keys[row["id"]]].append(row["id"])
        report = {
            "method": "static consumer replay on pinned PCK scripts, synthetic permissions, no game or images loaded",
            "pck_sha256": PACK_PIN, "script_sha256": self.script_shas,
            "original_groups": len(old_groups), "picture_ids": len(candidate), "reference_changes": len(changes),
            "original_favorite_key_map_sha256": sha(compact(favorite_keys).encode()),
            "unsafe_if_regrouped_rows": sum(favorite_keys[r["id"]] != group(r) for r in candidate),
            "heterogeneous_display_groups": sum(len({(by_id[k]["kind"], tuple(by_id[k]["routes"])) for k in ids}) > 1
                                               for ids in old_groups.values()),
            "reused_recalls": len(reference["recalls"]), "recalls_with_runtime_coda": len(reference["recalls"]) + 1,
            "coda": {"id": "recall:OT:" + CODA, "picture_id": self.coda_id,
                     "gate": ["ot_flags", self.coda_slot["G_flag"]], "entry_pc": self.coda_slot["entry"]["entry_pc"],
                     "ret_pc": self.coda_slot["return"]["ret_pc"]},
            "flow_original_cg_ids": len(self.flow_ids),
            "flow_ids_that_would_break_on_reclassification": sorted(k for k in self.flow_ids if by_id[k]["kind"] != "cg"),
            "all_ages_recalls": len(self.rating["all_ages_recall_entries"]),
            "order": ORDER, "filters": {}, "permission_checks": 0,
        }
        # Check every individual gate and visit, including the priority of gates over visits.
        for old in self.rows:
            new = by_id[old["id"]]
            states = [(set(), set(), False, False), (set(), set(), True, True)]
            states.extend([({tuple(g)}, set(), False, True) for g in old["gates"]])
            states.extend([(set(), {v}, False, not old["gates"]) for v in old["visits"]])
            for flags, visits, cleared, expected in states:
                check(allowed_picture(old, flags, visits, cleared) == expected ==
                      allowed_picture(new, flags, visits, cleared), ("permission replay", old["id"]))
            report["permission_checks"] += len(states)
        for restricted, mode in ((False, "full"), (True, "all_ages")):
            rows = self.visible(restricted)
            ids = [r["id"] for r in rows]
            check(len(ids) == len(set(ids)) and set(ids) == (self.safe if restricted else set(self.by_id)), mode)
            report["filters"][mode] = stats = {
                "rows": len(rows), "original_id_order_sha256": sha(compact(ids).encode()), "tabs": {}}
            projected = {r["id"]: view(r, display) for r in rows}
            check(all(v["kind"] == by_id[k]["kind"] and v["routes"] == by_id[k]["routes"]
                      for k, v in projected.items()), "projection")
            per_tab = defaultdict(list)
            for tab in ["all", *ORDER, "background", "cutin", "other"]:
                matched = [r for r in rows if matches(projected[r["id"]], tab)]
                groups = defaultdict(list)
                for row in matched:
                    groups[group(row)].append(row["id"])
                    per_tab[row["id"]].append(tab)
                check(all(set(group_ids) <= set(old_groups[gid]) for gid, group_ids in groups.items()), tab)
                stats["tabs"][tab] = {"rows": len(matched), "groups": len(groups),
                                      "original_rows": sum(matches(r, tab) for r in rows)}
                if tab == "all":
                    check([r["id"] for r in matched] == ids, "all list reordered")
            for key in ids:
                new = by_id[key]
                expected = new["routes"] if new["kind"] == "cg" else [new["kind"]]
                check(per_tab[key] == ["all", *expected], ("route filter/order", key))
            stats["multi_route_rows"] = sum(len(v["routes"]) > 1 for v in projected.values())
            stats["original_group_order_sha256"] = sha(compact(list(dict.fromkeys(group(r) for r in rows))).encode())
            stats["profiles"] = self.profile_replay(rows, by_id, display, favorite_keys)
        return report
