"""Build the read-only file:// index. Run from any directory with Python 3.11+."""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import struct

HERE = Path(__file__).resolve().parent
Q = HERE.parent
ROOT = HERE.parents[5]
RES = HERE.parents[2].relative_to(ROOT)
OUT = HERE
ORIGINS = {
    "g": Path("成品/我们没有翅膀 重制版/formal_data/gallery-catalog/objects"),
    "h": RES / "美术统一_超分/CG背景",
    "a": RES / "游戏资源库/美术/现行",
}
KEYS = {"g": 1159, "h": 1361, "a": 1022}
KEY_SHA = "c35620445e95b357a3453b1f0f5770961924d83465188923ae0986748a755c2a"
KINDS = {"cg", "background", "cutin", "other", "uncertain"}
FLAGS = ("multi", "changed", "review", "preview_ok")
SHA = re.compile("[a-f0-9]{64}")
SCOPE = ["images", "media"]
SCHEMA = "wingless-browser/1"
IMAGES = ["keys.jsonl", "variants.jsonl"]
ART_INPUTS = ["library/manifest.json", "library/objects.jsonl", "library/entries.jsonl", "library/纠错明细.tsv", "links/links.jsonl",
              "links/selected.jsonl", "links/hd-provenance.jsonl",
              "visual/visual.jsonl", "cast/cast.jsonl", "kinds/kinds.jsonl", *["images/" + name for name in IMAGES]]
ALL_INPUTS = ART_INPUTS + ["editions/groups.jsonl", "editions/summary.json", "media/freeze.json",
                           "images/sources.jsonl", "media/references.jsonl", "media/redirects.jsonl"] + [f"{section}/{name}" for section in SCOPE
                           for name in ("objects.jsonl", "aliases.jsonl", "summary.json")]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def lines(path):
    with path.open(encoding="utf-8-sig") as f:
        for line in f:
            yield json.loads(line)


def unique(path, field="key"):
    rows = {}
    for row in lines(path):
        k = row[field]
        require(k not in rows, ("duplicate", path, k))
        rows[k] = row
    return rows


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def script(var, data):
    encoded = compact(data).replace("<", r"\u003c").replace("\u2028", r"\u2028").replace("\u2029", r"\u2029")
    return f"window.{var}={encoded};\n".encode()


def read(path):
    return json.loads(path.read_bytes())


def same_key(row, key):
    return all(row[f] == key[f] for f in ("key", "path", "sha256"))


def preview_approved(row, visual):
    """No fallback to a sibling key, gallery label, shared bytes, or shared visual group."""
    if not visual or row["preview_ok"] is not True or visual.get("preview_ok") is not True:
        return False
    if (row["review"] is not False or visual.get("review") is not False or row["conflicts"]
            or row["pending"] or row["rating_hits"]):
        return False
    if not same_key(row, visual) or visual["kind"] != row["kind"] or row["kind"] == "uncertain":
        return False
    if row["key"].startswith("g:") and row["gallery_gate"] != "all_ages":
        return False
    if row["gallery_gate"] not in ("", "all_ages"):
        return False
    if row["age_gate"] not in ("all_ages", "unknown"):
        return False
    if row["selected_gate"] not in ("", "all_ages", "unknown"):
        return False
    if not isinstance(visual.get("age_evidence"), dict):
        return False
    if not row["key"].startswith("g:"):
        age = visual.get("age_evidence", {})
        source = age.get("selected_source_key", age.get("source_key"))
        if not row["selected_source_key"] or (source and source != row["selected_source_key"]):
            return False
        if row["selected_gate"] != "all_ages" and not source:
            return False
    if row["visual_age_gate"] != "all_ages" or visual.get("age_gate") != "all_ages":
        return False
    if not (row["age_evidence"] and row["age_evidence"] == visual.get("age_evidence") and visual.get("inspection")):
        return False
    return bool(visual.get("evidence"))


def check_original(row):
    """Read exact original PNG bytes without decoding; never write media or follow aliases."""
    path = PurePosixPath(row["path"])
    origins = [ORIGINS[row["key"][0]]]
    if row["key"].startswith("g:"):
        origins.append(Path("成品/我们没有翅膀 重制版/formal_data/image-library/objects"))
    require(not path.is_absolute() and row["path"] == str(path) and path.suffix.lower() == ".png"
            and not any(c in row["path"] for c in "\\:%?#\0")
            and ".." not in path.parts and any(path.is_relative_to(x.as_posix()) for x in origins), ("unsafe path", path))
    file = ROOT.joinpath(*path.parts)
    require(file.resolve(strict=True) == file and file.is_file(), ("nonlocal", path))
    with file.open("rb") as f:
        before = os.fstat(f.fileno())
        header = f.read(24)
        require(header[:16] == b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR", ("not PNG", path))
        require(struct.unpack(">II", header[16:24]) == (row["width"], row["height"]), ("dimensions", path))
        f.seek(0)
        sha = hashlib.file_digest(f, "sha256").hexdigest()
        after = os.fstat(f.fileno())
    require(stat.S_ISREG(before.st_mode) and before.st_size == after.st_size == row["bytes"]
            and before.st_mtime_ns == after.st_mtime_ns and sha == row["sha256"], ("original changed", path))


def inventory(section, wanted=None):
    """Pack the textual reverse index only. Each stored path is a directory/basename pair."""
    folder = Q / section
    objects = unique(folder / "objects.jsonl", "sha256")
    summary = read(folder / "summary.json")
    groups, dirs, roles, seen, physical, proofs = {}, {}, {}, set(), {}, {}
    for sha, obj in objects.items():
        require(SHA.fullmatch(sha) and obj["path_count"] >= obj["physical_count"] >= 1, ("shape", section, sha))
        groups[sha] = [sha, obj["bytes"], obj["physical_count"], []]
    for alias in lines(folder / "aliases.jsonl"):
        path, sha = alias["path"], alias["sha256"]
        p = PurePosixPath(path)
        require(path not in seen and not p.is_absolute() and ".." not in p.parts and ":" not in path
                and path == str(p) and "\\" not in path, ("alias", section, path))
        seen.add(path)
        group = groups[sha]
        require(group[1] == alias["bytes"], ("size", section, path))
        role = alias["role"]
        require(isinstance(role, str), ("role", section, path))
        d = str(p.parent)
        identity = compact(alias["physical_id"])
        # Identity is scoped to an object for display, not inferred from paths or labels.
        ids = physical.setdefault(sha, {})
        entry = [dirs.setdefault(d, len(dirs)), p.name, roles.setdefault(role, len(roles)),
                 ids.setdefault(identity, len(ids) + 1)]
        if path == objects[sha]["canonical_path"]:
            group[3].insert(0, entry)
        else:
            group[3].append(entry)
        if wanted and sha in wanted:
            proofs[path] = sha
    totals = collections.Counter()
    for sha, size, count, aliases in groups.values():
        obj = objects[sha]
        require(len(aliases) == obj["path_count"] and count == len(physical[sha]), ("counts", section, sha))
        canonical = PurePosixPath(obj["canonical_path"])
        require(aliases[0][:2] == [dirs[str(canonical.parent)], canonical.name], ("canonical", section, sha))
        totals.update(object_count=1, path_count=len(aliases), physical_count=count,
                      logical_bytes=size * len(aliases), physical_bytes=size * count, unique_bytes=size,
                      duplicate_groups=int(len(aliases) > 1))
    for name, n in totals.items():
        field = "object_bytes" if name == "unique_bytes" and "object_bytes" in summary else name
        if field in summary:
            require(n == summary[field], ("summary", section, name, n, summary[field]))
    require(summary["reclaimed_bytes"] == 0, ("reclaimed", section))
    totals["reclaimed_bytes"] = 0
    # Native identifiers and declared byte-identical aliases are lookup evidence only.
    # Exclude policy substitutions, which explicitly refer to different bytes.
    refs = collections.defaultdict(list)
    if section == "images":
        for row in lines(folder / "sources.jsonl"):
            refs[row["sha256"]].append([row["source"], row["asset_key"]])
    else:
        for row in lines(folder / "references.jsonl"):
            refs[row["sha256"]].extend(row.get("raw_asset", []))
        for row in lines(folder / "redirects.jsonl"):
            if row["kind"] == "declared_exact":
                refs[row["sha256"]].append(["旧引用", row["old_uri"].removeprefix("res://")])
    for sha, group in groups.items():
        group.append(refs.get(sha, []))
    require(refs.keys() <= groups.keys(), ("unmatched references", section))
    return {"stats": dict(totals), "dirs": list(dirs), "roles": list(roles), "groups": list(groups.values())}, proofs


def read_library(pins):
    root = Q / "library"
    man = read(root / "manifest.json")
    require(man["schema"] == "wingless-art-library/1", "library version")
    for name in ("entries.jsonl", "objects.jsonl", "纠错明细.tsv"):
        require(man["outputs"][name] == pins["library/" + name], ("stale library output", name))
    for name in ("visual/visual.jsonl", "images/keys.jsonl", "images/aliases.jsonl", "links/links.jsonl",
                 "links/selected.jsonl", "cast/cast.jsonl", "kinds/kinds.jsonl"):
        rel = (Q / name).relative_to(ROOT).as_posix()
        require(man["inputs"][rel] == pins[name], ("stale library input", name))
    # Check the original authorizations and any supplementary evidence snapshots pinned by this release.
    prefix = Q.relative_to(ROOT).as_posix() + "/"
    for rel, expected in man["inputs"].items():
        if not rel.startswith(prefix) or rel[len(prefix):] in pins:
            continue
        file = ROOT / rel
        require(file.resolve(strict=True).is_relative_to(Q) and digest(file) == expected,
                ("stale supporting evidence", rel))
    formal = Path("成品/我们没有翅膀 重制版")
    for path in (formal / "formal_data/age-rating-r01.json", formal / "formal_data/gallery-catalog/index.json",
                 formal / "Wingless.pck", RES / "美术统一/清单_CG背景.tsv", RES / "游戏资源库/美术/索引.jsonl"):
        require(man["inputs"][path.as_posix()] == digest(ROOT / path), ("original input changed", path))
    require(pins["images/keys.jsonl"] == KEY_SHA, "unexpected key baseline")
    keys = unique(Q / "images/keys.jsonl")
    rows = unique(root / "entries.jsonl")
    with (root / "纠错明细.tsv").open(encoding="utf-8-sig", newline="") as source:
        table = csv.DictReader(source, delimiter="\t")
        for number, (r, line) in enumerate(zip(rows.values(), table, strict=True), 2):
            require(table.line_num == number and line["来源键"] == r["key"] and line["SHA256"] == r["sha256"]
                    and line["核定分类"] == r["kind"] and line["个人CG归属"] == "、".join(r["personal_routes"]),
                    ("correction table identity", number))
    objects = unique(root / "objects.jsonl", "sha256")
    visual = unique(Q / "visual/visual.jsonl")
    require(rows.keys() == keys.keys() and visual.keys() <= rows.keys(), "unexpected key set")
    require(collections.Counter(k[0] for k in keys) == KEYS, "incomplete key set")
    by_hash = collections.defaultdict(set)
    allow = {}
    links = unique(Q / "links/links.jsonl")
    for key, row in rows.items():
        known = keys[key]
        require(same_key(row, links[key]), ("link mismatch", key))
        row["source_names"] = list(dict.fromkeys(x["name"] for x in links[key].get("origins", []) if x.get("name")))
        require(same_key(row, known) and all(row[f] == known[f] for f in ("bytes", "width", "height")),
                ("unexpected file", key))
        require(all(type(row[f]) is bool for f in FLAGS) and row["kind"] in KINDS, ("invalid flags", key))
        require(set(row["related_keys"]) <= rows.keys(), ("external relation", key))
        require(not row["personal_routes"] or row["kind"] == "cg", ("non-CG personal assignment", key))
        by_hash[row["sha256"]].add(key)
        if row["preview_ok"] is True:
            require(preview_approved(row, visual.get(key)), ("missing or inconsistent preview evidence", key))
            check_original(row)
            allow[key] = [row["path"], row["sha256"], row["width"], row["height"]]
    require(by_hash.keys() == objects.keys() and all(sorted(by_hash[s]) == sorted(objects[s]["keys"])
            for s in objects), "library object map")
    return rows, by_hash, allow


def edition_table(rows, pins):
    summary = read(Q / "editions/summary.json")
    require(summary["library_sha256"] == pins["library/entries.jsonl"] and
            summary["groups_sha256"] == pins["editions/groups.jsonl"], "edition snapshot mismatch")
    for name in ("images/keys.jsonl", "images/objects.jsonl", "images/aliases.jsonl", "images/sources.jsonl",
                 "links/hd-provenance.jsonl", "links/selected.jsonl", "links/links.jsonl"):
        rel = (Q / name).relative_to(ROOT).as_posix()
        require(summary["inputs"][rel] == pins[name], ("stale edition input", name))
    for source in (RES / "游戏资源库/美术/索引.jsonl", RES / "美术统一_超分/超分清单.tsv",
                   RES / "游戏资源库/原始媒体/manifest-OTR.jsonl"):
        require(summary["inputs"][source.as_posix()] == digest(ROOT / source), ("edited edition source", source))
    return encode_editions(rows, lines(Q / "editions/groups.jsonl"), summary["group_count"])


def encode_editions(rows, groups, expected_count):
    positions = {k: i for i, k in enumerate(rows)}
    ids, covered, hashes, output = set(), set(), set(), []
    for group in groups:
        gid = group["group_id"]
        keys = set(group["keys"])
        require(gid not in ids and gid.startswith("ed:") and keys <= rows.keys() and keys.isdisjoint(covered),
                ("invalid edition", gid))
        preferred = group["preferred_keys"]
        parts = [key for p in group["partitions"] for key in p["keys"]]
        require(0 < group["key_count"] == len(keys) == len(group["keys"]) == len(preferred) == len(parts)
                and set(preferred) == set(parts) == keys, ("missing or repeated edition member", gid))
        digests = {rows[key]["sha256"] for key in keys}
        require(hashes.isdisjoint(digests) and digests == set(group["sha256s"]) and
                len(digests) == len(group["sha256s"]) == group["object_count"], ("overlap", gid))
        count = len(digests)
        kind = "versions" if count > 1 else "aliases" if len(keys) > 1 else "single"
        require(group["mode"] == kind, ("unexpected edition mode", gid))
        if count > 1:
            require(len(group["partitions"]) == 1 and group["basis"], ("unverified version", gid))
        # Preserve approved priority but never store any group-level preview state.
        output.append({"id": gid, "slots": [positions[key] for key in preferred], "files": count,
                       "basis": group["basis"], "partitions": len(group["partitions"])})
        ids.add(gid)
        covered.update(keys)
        hashes.update(digests)
    require(len(output) == expected_count and covered == rows.keys(), "edition coverage")
    return output


def make_cards(rows, by_hash, allow, version, counts, path_count, editions):
    # Avoid copying long diagnostic and scene lists into the first paint where possible.
    front = ("key path sha256 bytes width height label kind routes people primary companions multi "
             "sources source_keys source_names selected_source selected_source_key personal_routes personal_gallery "
             "personal_gallery_selected archival_gallery "
             "visits review preview_ok changed old_kind old_routes gallery_group person_count compat_kind compat_routes")
    detail = ("reason evidence conflicts pending gates story_routes preview_reason age_gate visual_age_gate "
              "gallery_gate age_evidence related_keys compat_status selected_gate selected_gallery_keys "
              "native_gallery gallery_candidates gallery_evidence unidentified_count "
              "person_count_is_lower_bound reviewed_gallery personal_basis personal_pending")
    index, facts = [], []
    for row in rows.values():
        index.append({f: row[f] for f in front.split()})
        facts.append({f: row[f] for f in detail.split()})
    variants = []
    for variant in lines(Q / "images/variants.jsonl"):
        shas = list(dict.fromkeys(s for s in variant["sha256s"] if s in by_hash))
        if len(shas) > 1:
            variants.append([shas, variant["basis"], variant["reuse"]])
    catalog = {"schema": SCHEMA, "version": version, "levels": len(Q.relative_to(ROOT).parts),
               "index": index, "allow": allow, "stats": counts, "pathCount": path_count, "editions": editions}
    detail_data = {"version": version, "details": facts, "variants": variants}
    return catalog, detail_data


def save(path, contents, check):
    if path.is_file() and path.read_bytes() == contents:
        return
    require(not check, ("index drift", path.name))
    require(not path.exists(), ("existing file differs, build a new reviewed version", path.name))
    stage = path.with_name(path.name + ".building")
    with stage.open("xb") as stream:
        stream.write(contents)
    stage.rename(path)


def main(check):
    pins = {name: digest(Q / name) for name in ALL_INPUTS}
    media = read(Q / "media/freeze.json")
    require(media["version"] == read(Q / "media/summary.json")["schema"], "media freeze and summary differ")
    for name in ("objects.jsonl", "aliases.jsonl", "summary.json", "references.jsonl", "redirects.jsonl"):
        require(media["sha256"][name] == pins["media/" + name], ("media snapshot mismatch", name))
    version = hashlib.sha256(compact(pins).encode()).hexdigest()[:16]
    rows, by_hash, allow = read_library(pins)
    output, counts, path_count = {}, {}, {}
    for section in SCOPE:
        data, proof = inventory(section, by_hash if section == "images" else None)
        counts[section] = data["stats"]
        if section == "images":
            require(all(proof.get(r["path"]) == r["sha256"] for r in rows.values()), "aliases disagree with library")
            path_count = {g[0]: len(g[3]) for g in data["groups"] if g[0] in by_hash}
        data["version"] = version
        output[section + ".js"] = script("WINGS_" + section.upper(), data)
        del data, proof
    editions = edition_table(rows, pins)
    catalog, detail = make_cards(rows, by_hash, allow, version, counts, path_count, editions)
    output["cards.js"] = script("WINGS_CARDS", catalog)
    output["detail.js"] = script("WINGS_DETAIL", detail)
    summary = {"schema": SCHEMA, "version": version, "keys": len(rows), "objects": len(by_hash), "editions": len(editions),
               "preview_keys": len(allow), "preview_objects": len({v[1] for v in allow.values()}),
               "counts": counts, "inputs": pins,
               "outputs": {k: hashlib.sha256(v).hexdigest() for k, v in output.items()}}
    output["manifest.json"] = (json.dumps(summary, ensure_ascii=False, indent=2) + "\n").encode()
    require(all(digest(Q / name) == val for name, val in pins.items()), "inputs changed while building")
    for name in output:
        if (OUT / name).exists():
            require((OUT / name).read_bytes() == output[name], ("existing output differs", name))
    for name, contents in output.items():
        save(OUT / name, contents, check)
    print("Verified" if check else "Built", version, len(rows), "keys", len(by_hash), "objects",
          len(allow), "preview keys", counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    main(parser.parse_args().check)
