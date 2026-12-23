"""Check curated CG decisions against local, text-only catalogs. No image is opened."""
from collections import Counter, defaultdict
from pathlib import Path
import ast
import hashlib
import json
import re

HERE = Path(__file__).resolve().parent
P, W, ROOT = (HERE.parents[i] for i in (0, 4, 6))
F = ROOT / "成品/我们没有翅膀 重制版/formal_data"
CALLS = F / "image-library"
ART = W / "资源组/美术统一/1080p批量超分/本地超分交接/全角色事件CG盘点/全覆盖及原场索引.jsonl"


def read(path):
    return json.loads(path.read_text("utf-8-sig"))


def lines(path):
    with path.open(encoding="utf-8-sig") as stream:
        for row in stream:
            yield json.loads(row)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def addresses(age):
    lookup = defaultdict(list)
    for rec in read(CALLS / "index.json")["scenes"]:
        scene = rec["scene"]
        sid = rec["source"] + ":" + scene
        if sid in age["scenes"] or scene.startswith("@") or scene.split(".")[0].lower() in (
                "gallery", "main", "staff"):
            continue
        meta = CALLS / rec["file"]
        require(meta.suffix == ".json" and digest(meta) == rec["sha256"], rec["file"])
        for sel in read(meta)["selections"]:
            q = sel["request"]
            site = q["site"]
            if isinstance(site, dict):
                site = "CODE " + str(site.get("pc", site.get("offset")))
            lookup[sid, q["asset_key"].casefold()].append(f"{sid} · {q['role']} @ {site}")
    return lookup


def motion_holds():
    # Read literal hold lists without executing the graphics pipeline.
    out = set()
    for path in (P / "cg").glob("*.py"):
        tree = ast.parse(path.read_text("utf-8-sig"))
        for call in ast.walk(tree):
            if (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and
                    call.func.id == "hold" and call.args and isinstance(call.args[0], ast.Constant)):
                out.update("cg:" + k for k in call.args[0].value.split())
    return out


def main():
    source = P / "catalog/cg.jsonl"
    path = HERE / "decisions.jsonl"
    all_rows = list(lines(source))
    pool = {r["id"]: r for r in all_rows if r["eligible"]}
    rows = list(lines(path))
    require(len(rows) == len(pool) == sum(r["eligible"] for r in all_rows), "coverage")
    require({r["id"] for r in rows} == set(pool), "unknown or duplicate id")
    rating = read(F / "age-rating-r01.json")
    allow = set(rating["all_ages_gallery_entries"])
    deny = set(rating["gallery_entries"])
    blocked = {k.casefold() for k in rating["gallery_assets"]}
    gallery = {q["id"]: q for q in read(F / "gallery-catalog/index.json")["pictures"] if q["kind"] == "cg"}
    prior = {q["id"]: q for q in lines(ART)}
    reviewed = defaultdict(set)
    for r in lines(W / "资源组/游戏资源库/美术/索引.jsonl"):
        reviewed[r["job_id"]].add((r.get("content_review") or {}).get("classification"))
    calls = addresses(rating)
    counts = defaultdict(Counter)
    reasons, hashes = Counter(), defaultdict(set)
    ordinary, no_call, mixed = set(), [], []
    for row in rows:
        key, mode = row["id"], row["decision"]
        require(mode in ("ordinary", "hold") and set(row) == {"id", "decision", "reason", "evidence"}, key)
        require(row["reason"] and row["evidence"] and not re.search(r"[A-Za-z]:[\\/]|[「」]", str(row)), key)
        r = pool[key]
        hashes[r["sha256"]].add(mode)
        counts[r["source"]][mode] += 1
        g = set(r["gallery_ids"])
        require(g and g <= gallery.keys() and g <= allow and not g & deny, key)
        require(not any(m["asset_key"].casefold() in blocked for m in r["members"]), key)
        signatures = {s for v in r["visits"] for m in r["members"] if m["source"] == v.split(":")[0]
                      for s in calls.get((v, m["asset_key"].casefold()), [])}
        if not signatures:
            no_call.append(key)
        if mode == "hold":
            reasons[row["reason"]] += 1
            continue
        ordinary.add(key)
        ev = row["evidence"]
        signature = ev.split(" | ")[0]
        gid = ev.split(" | 全年龄鉴赏 ")[-1]
        sid = signature.split(" · ")[0]
        require(signature in signatures and sid not in rating["scenes"], key)
        require(gid in g and sid in gallery[gid]["visits"] and r["art_id"] in ev, key)
        if set(r["visits"]) & set(rating["scenes"]):
            mixed.append(key)
        if r["source"] == "Prelude":
            require(r["art_id"].startswith("prelude:") and sid.startswith("Prelude:p0"), key)
        else:
            a = prior[r["art_id"]]
            require(a["class"] in ("普通画面", "已有 1920×1080") and
                    a["lane"] in ("普通事件CG", "背景调用的事件图"), key)
            require("adult_confirmed" not in reviewed[a["id"]], key)
            if a["disposition"] in ("human_content_scope_hold_unsubmitted", "not_submitted_source_review"):
                require(key in {"cg:asu21", "cg:asu21a", "cg:asu21b"}
                        and "ordinary_confirmed" in reviewed[a["id"]], key)
    require(all(len(x) == 1 for x in hashes.values()), "different decisions for identical files")
    stale = motion_holds() & ordinary
    require(not stale, f"motion hold requires review: {sorted(stale)}")
    print(json.dumps(dict(catalog_sha256=digest(source), decisions_sha256=digest(path),
                          rows=len(rows), ordinary=len(ordinary), hold=len(rows) - len(ordinary),
                          ordinary_unique=sum(m == {"ordinary"} for m in hashes.values()),
                          direct_non_rated_calls=len(rows) - len(no_call), no_non_rated_call=no_call,
                          mixed_but_positive=len(mixed), sources=counts, hold_reasons=reasons,
                          conflict_count=len(stale)), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
