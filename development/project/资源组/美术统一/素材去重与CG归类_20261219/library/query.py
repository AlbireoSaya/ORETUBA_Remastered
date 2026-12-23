"""Query local metadata by source key, picture ID, original group, file, name or SHA. No image output."""
from __future__ import annotations

import argparse

from gallery import HERE, ORDER, ROOT, CATALOG, RATING, check, compact, digest, parse, rel
from sources import KINDS, KEYS, PANELS, SELECTED, records
from local_calls import PINS
from cg_admission import ADMITTED, ADMITTED_PIN, PROOF, SIGNED


def query(folder, text="", *, kind=None, route=None, on_screen=None, person=None, source=None, personal_gallery=None,
          selected_gallery=None, archival_gallery=None, reviewed_gallery=None, story_route=None, trial_cg=False,
          multi=False, preview=False, review=False, changed=False, details=False):
    manifest = parse((folder / "manifest.json").read_bytes())
    check(manifest["schema"] == "wingless-art-library/1", "unrecognised library")
    files = ["entries.jsonl", "objects.jsonl", "aliases.jsonl"]
    for name in files:
        check(manifest["outputs"][name] == digest(folder / name), ("changed output", name))
    if preview:
        for path in (CATALOG, RATING, KEYS, SELECTED, *PANELS.values(), *PINS):
            check(manifest["inputs"].get(rel(path)) == digest(path), ("stale preview source", rel(path)))
    if trial_cg:
        for path in (ADMITTED, PROOF, SIGNED):
            check(manifest["inputs"].get(rel(path)) == digest(path), ("stale CG admission", rel(path)))
        check(digest(ADMITTED) == ADMITTED_PIN, "frozen trial CG roster changed")
        trial_keys = {r["key"] for _, r in records(ADMITTED)}
    refs = {row["sha256"]: row for _, row in records(folder / "objects.jsonl")}
    needle = text.casefold().replace("\\", "/")
    result = {}
    for _, row in records(folder / "entries.jsonl"):
        if source and row["key"][0] != source:
            continue
        if (kind and row["kind"] != kind or route and route not in row["personal_routes"]
                or on_screen and on_screen not in row["routes"] or person and person not in row["people"]):
            continue
        if personal_gallery and personal_gallery not in row["personal_gallery"]:
            continue
        if selected_gallery and selected_gallery not in row["personal_gallery_selected"]:
            continue
        if archival_gallery and archival_gallery not in row["archival_gallery"] + row["personal_gallery"]:
            continue
        if reviewed_gallery and reviewed_gallery not in row["reviewed_gallery"]:
            continue
        if story_route and not any(story_route.casefold() in tag.casefold() for tag in row["story_routes"]):
            continue
        if trial_cg:
            check(row["trial_cg_admitted"] is (row["key"] in trial_keys), "unexpected CG admission")
            if not row["trial_cg_admitted"]:
                continue
        if multi and not row["multi"] or review and not row["review"] or changed and not row["changed"]:
            continue
        if preview and not row["preview_ok"]:
            continue
        if needle.startswith(("g:", "h:", "a:", "picture:")):
            if needle not in (row["key"].casefold(), row["id"].casefold()):
                continue
        elif needle and not any(needle in v.casefold() for v in [
            row["key"], row["id"], row["sha256"], row["label"], row["gallery_group"], row["path"],
            *row["source_keys"], *row["visits"], *row["people"], *row["job_ids"],
        ]):
            continue
        if preview:
            # Verify the exact file selected. Another key of the same SHA cannot confer permission.
            obj = ROOT / row["path"]
            check(obj.resolve(strict=True) == obj and digest(obj) == row["sha256"], (row["key"], "file changed"))
        result.setdefault(row["sha256"], []).append(row if details else {
            f: row[f] for f in ("key", "label", "kind", "people", "person_count", "person_count_is_lower_bound",
                                "unidentified_count", "routes", "personal_routes", "personal_basis", "reviewed_gallery", "personal_gallery",
                                "personal_gallery_selected", "archival_gallery", "story_routes", "multi", "review",
                                "trial_cg_admitted", "trial_excluded",
                                "preview_ok", "preview_reason", "path")})
    for digest_value, matches in result.items():
        obj = refs[digest_value]
        yield {"sha256": digest_value, "total_aliases": len(obj["keys"]),
               "alias_keys": [r["key"] for r in matches] if preview else obj["keys"], "matched": matches}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("text", nargs="?", default="")
    parser.add_argument("--kind", choices=sorted(KINDS))
    parser.add_argument("--route", choices=ORDER, help="个人 CG，优先按已核主角，缺主角证据时使用有据归属")
    parser.add_argument("--on-screen", choices=ORDER, help="CG 中出现的七位角色，含陪同人物")
    parser.add_argument("--person", help="完整中文姓名")
    parser.add_argument("--personal-gallery", choices=ORDER, help="仅限原作个人鉴赏归属，不按画中人筛选")
    parser.add_argument("--selected-gallery", choices=ORDER, help="仅限本版本所选原档直接归属")
    parser.add_argument("--archival-gallery", choices=ORDER, help="按原作页导航，含原页上的非 CG 部件")
    parser.add_argument("--reviewed-gallery", choices=ORDER + ["other"], help="按 NP 已有独审记录筛选")
    parser.add_argument("--story-route", help="按剧情标签的部分文字查询")
    parser.add_argument("--trial-cg", action="store_true", help="限试演 CG 独立名单，仍需试演自身许可")
    parser.add_argument("--source", choices=["g", "h", "a"])
    for flag in ("multi", "preview", "review", "changed", "details", "count"):
        parser.add_argument("--" + flag, action="store_true")
    options = vars(parser.parse_args())
    count = options.pop("count")
    objects = list(query(HERE, **options))
    if count:
        print(compact({"objects": len(objects), "source_keys": sum(len(obj["matched"]) for obj in objects)}))
    else:
        for obj in objects:
            print(compact(obj))


if __name__ == "__main__":
    main()
