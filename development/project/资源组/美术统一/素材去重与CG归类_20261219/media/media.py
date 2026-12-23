"""Look up one byte object, original use or release URI. Never launch a media player."""
import argparse
from collections import defaultdict
from functools import lru_cache
import json
import os
from pathlib import Path
import re
import sqlite3

from fingerprints import HERE, ROOT, D, DB, digest, read, require, catalog
from sources import MANUSCRIPT, AUDIO, POLICY, EXACT
from conditions import owner_matches, OWNER_KEYS


def table(name, token=None):
    match = None if token is None else token.encode("utf-8")
    with (HERE / f"{name}.jsonl").open("rb") as stream:
        for line in stream:
            if match is None or match in line:
                yield json.loads(line)


def metadata(sha):
    return next(row for row in table("objects", sha) if row["sha256"] == sha)


@lru_cache(maxsize=1)
def uri_tables():
    rules = {row["old_uri"]: row for row in table("redirects")}
    candidates = defaultdict(list)
    for item in table("candidates"):
        candidates[item["uri"]].append(item)
    return rules, candidates


def resolve(target, owner=None, *, supplied_sha=None, supplied_bytes=None):
    """Return the indexed content association with its kind. No execution is implied."""
    target = target.replace("\\", "/").removeprefix("m:")
    if re.fullmatch("[0-9A-Fa-f]{64}", target):
        code = target.lower()
        require(any(r["sha256"] == code for r in table("objects", code)), "unknown sha256")
        return code, "content"
    if target.startswith("res://"):
        rules, candidates = uri_tables()
        if target in rules:
            rule = rules[target]
            if rule["kind"] == "declared_exact":
                return rule["sha256"], dict(rule)
            matched = owner_matches(rule, owner)
            supplied_ok = (supplied_sha is None or supplied_sha == rule["old_sha256"]) and (
                supplied_bytes is None or supplied_bytes == rule["old_bytes"])
            select = matched and supplied_ok
            original = rule["old_sha256"] if rule["old_uri_also_present"] else None
            result = {**rule, "owner_identity_match": matched, "supplied_metadata_match": supplied_ok,
                      "selection": "conditional_target" if select else ("physical_original" if original else "unbound"),
                      "runtime_admission": "not_tested"}
            return (rule["read_sha256"] if select else original), result
        if target in candidates:
            markers = candidates[target]
            item = markers[0]
            require(all(m["sha256"] == item["sha256"] for m in markers), target)
            return item["sha256"], {"kind": item["kind"], "uri": target,
                                    "relation": "physical_reference" if item.get("physical_uri") else "static_association",
                                    "runtime_admission": "not_tested", "references": markers}
        target = (D / target.removeprefix("res://")).as_posix()
    for row in table("aliases", target):
        if row["path"] == target:
            return row["sha256"], "physical_path"
    raise ValueError("unknown path or URI")


def display_line(source, scene, step, manuscripts):
    if not step:
        return {}
    ref = manuscripts.get(source, {}).get(scene)
    if not ref:
        return {}
    path = MANUSCRIPT.parent / ref["file"]
    require(path.is_relative_to(MANUSCRIPT.parent / "scenes") and ".." not in path.parts
            and digest(path) == ref["sha256"], path)
    row = read(path)["steps"].get(step)
    if not row:
        return {}
    return {"display": {k: row[k] for k in ("speaker", "voice_hint", "seq", "site") if k in row},
            "manuscript": path.as_posix(), "step_id": step}


def source_use(db, number, scripts):
    row = dict(db.execute("SELECT * FROM original_use WHERE id=?", (number,)).fetchone())
    obj = {k: row[k] for k in ("id", "domain", "record_key", "source", "scene", "coordinate",
                                "pc", "use_id", "asset_key", "role", "kind", "status", "recipe_id")}
    obj["site"] = json.loads(row["site_json"]) if row["site_json"] else None
    obj["parts"] = [dict(x) for x in db.execute(
        "SELECT slot,object_sha256 FROM recipe_part WHERE recipe_id=? ORDER BY slot", (row["recipe_id"],))]
    obj["evidence"] = row["evidence_label"]
    obj["gate"] = json.loads(row["gate_json"]) if row["gate_json"] else None
    provenance = json.loads(row["provenance_json"])
    obj["playback"] = {name: provenance[name] for name in (
        "activation", "playback_binding", "pcm_playback", "method", "cue", "media_edition",
        "original_resume", "owner_action", "predicates", "edition", "mode") if name in provenance}
    step = provenance.get("step_id")
    obj.update(display_line(row["source"], row["scene"], step, scripts))
    return obj


def uses(args):
    require(args.scene or args.use or args.asset or args.pc is not None, "provide scene, use, asset or PC")
    where = ["source=?", "kind IN ('audio','video')"]
    values = [args.source]
    for name, value in [("scene", args.scene), ("use_id", args.use), ("asset_key", args.asset),
                        ("pc", args.pc), ("role", args.role)]:
        if value is not None:
            where.append(name + "=?")
            values.append(value)
    db = catalog()
    db.row_factory = sqlite3.Row
    matched = [row[0] for row in db.execute("SELECT id FROM original_use WHERE " +
               " AND ".join(where) + " ORDER BY id", values)]
    scripts = read(MANUSCRIPT)["scenes"]
    items = [source_use(db, number, scripts) for number in matched[:args.limit]]
    db.close()
    movie_path = D / "presentation-movies.json"
    films = []
    if args.pc is None and args.role in (None, "movie"):
        for i, item in enumerate(read(movie_path)["movies"]):
            if item["source"] == args.source and all(
                    value is None or str(item.get(field, "")) == value
                    for field, value in (("asset_key", args.asset), ("use_id", args.use), ("scene", args.scene))):
                films.append({"index": i, "sha256": item["sha256"], "asset_key": item["asset_key"],
                              "subtitle_carriage": item.get("subtitle_carriage")})
    return {"catalog": DB.as_posix(), "total": len(matched), "results": items,
            "movie_catalog": movie_path.as_posix(), "matching_release_movies": films[:args.limit]}


def show(target, limit=4, owner=None, *, supplied_sha=None, supplied_bytes=None):
    sha, match = resolve(target, owner, supplied_sha=supplied_sha, supplied_bytes=supplied_bytes)
    extra = {}
    if isinstance(match, dict) and match.get("kind") == "different_bytes_policy":
        contexts = [r for r in table("policy-contexts") if r["index"] == match["index"]]
        extra["conditional_rule"] = {"target": metadata(match["read_sha256"]),
                                     "references": len(contexts),
                                     "identity_matches": sum(x["identity_match"] for x in contexts),
                                     "examples": contexts[:limit]}
    if sha is None:
        return {"match": match, "object": None, "aliases": [], "evidence": {}, **extra}
    refs = next(x for x in table("references", sha) if x["sha256"] == sha)
    paths = [a for a in table("aliases", sha) if a["sha256"] == sha]
    docs = read(HERE / "inputs.json")
    scripts = read(MANUSCRIPT)["scenes"]
    db = catalog()
    db.row_factory = sqlite3.Row
    examples = {}
    detail_cache = {}
    for field, markers in refs.items():
        if field == "sha256":
            continue
        if field == "r05":
            values = [source_use(db, n, scripts) | {"slot": slot} for n, slot in markers[:limit]]
        elif field in ("prelude_program", "prelude_program_different_bytes"):
            wanted = {n for n, j in markers[:limit]}
            with AUDIO.open(encoding="utf-8-sig") as fh:
                selected = {n: json.loads(ln) for n, ln in enumerate(fh, 1) if n in wanted}
            values = []
            for n, j in markers[:limit]:
                row = selected[n]
                result = {k: row[k] for k in ["id", "scene", "speaker", "operation", "voice_name",
                                              "origin_site", "activation"] if k in row}
                result.update({"line": n, "media": j, "source_sha256": row["media"][j].get("sha256")})
                values.append(result)
        elif field in ("old_uri_alias", "policy_original", "policy_target"):
            values = (read(EXACT)["aliases"] if field == "old_uri_alias" else read(POLICY)["entries"])
            values = [values[n] for n in markers[:limit]]
        elif field in ("raw_asset", "permanent_plan"):
            values = markers[:limit]
        else:
            values = []
            for n, pointer in markers[:limit]:
                doc = docs[n]
                path = Path(doc["path"])
                details = {}
                if field == "prelude_binding":
                    if n not in detail_cache:
                        detail_cache[n] = read(path)
                    binding = detail_cache[n]["bindings"][pointer]
                    details = {k: binding[k] for k in ("source_asset_key", "source_asset_keys",
                               "source_original_sha256", "catalog_byte_sha256", "content_grade") if k in binding}
                    pointer = "/bindings/" + str(pointer)
                elif path.name in ("presentation-movies.json", "oped-resources.json") and pointer.startswith("/movies/"):
                    if n not in detail_cache:
                        detail_cache[n] = read(path)
                    movie = detail_cache[n]["movies"][int(pointer.split("/")[2])]
                    details = {k: movie[k] for k in ("source", "asset_key", "scene", "use_id",
                               "subtitle_carriage", "video_fit", "duration_seconds", "runtime_verified") if k in movie}
                values.append({"path": doc["path"], "pointer": pointer, "views": doc.get("views", []), **details})
        examples[field] = {"count": len(markers), "items": values}
    db.close()
    return {"match": match, "object": metadata(sha), "aliases": paths, "evidence": examples, **extra}


def positive(x):
    value = int(x)
    if value <= 0:
        raise argparse.ArgumentTypeError("limit must be positive")
    return value


def main():
    os.chdir(ROOT)
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_subparsers(dest="command", required=True)
    mode.add_parser("summary")
    s = mode.add_parser("show", help="exact SHA-256, project path, m: key or res:// URI")
    s.add_argument("target")
    s.add_argument("--limit", type=positive, default=4)
    s.add_argument("--owner", nargs=6, metavar=("SOURCE", "SCENE", "SITE", "ROLE", "USE_ID", "ASSET_KEY"),
                   help="explicit identity for a conditional rule; no live playback claim")
    s.add_argument("--supplied-sha")
    s.add_argument("--supplied-bytes", type=int)
    u = mode.add_parser("use", help="pinpoint an original use in the r05 development catalog")
    u.add_argument("source", choices=["OT", "OTR", "OTA", "OTV", "NP", "Prelude"])
    for key in ("scene", "use", "asset", "role"):
        u.add_argument("--" + key)
    u.add_argument("--pc", type=int)
    u.add_argument("--limit", type=positive, default=10)
    v = mode.add_parser("verify")
    v.add_argument("--full", action="store_true", help="rehash all current media, capped at 28 MiB/s")
    args = parser.parse_args()
    if args.command == "summary":
        result = read(HERE / "summary.json")
    elif args.command == "show":
        owner = None
        if args.owner:
            owner = dict(zip(OWNER_KEYS, args.owner))
            owner["site"] = int(owner["site"])
            owner["use_id"] = int(owner["use_id"])
        result = show(args.target, args.limit, owner, supplied_sha=args.supplied_sha,
                      supplied_bytes=args.supplied_bytes)
    elif args.command == "use":
        result = uses(args)
    else:
        from validate import verify
        result = verify(args.full)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
