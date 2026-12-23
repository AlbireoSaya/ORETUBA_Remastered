"""Rebuild the independent art library, or validate it in memory. Never writes to a game directory."""
from __future__ import annotations

import argparse
import csv
import io
import re
from collections import Counter, defaultdict

from gallery import HERE, TEMP, Q, ROOT, Gallery, check, compact, digest, rel, sha
from cg_admission import ADMITTED, PROOF, SIGNED, compare
from sources import SOURCES, COVERAGE, HELD_PERSONAL, panels, records, scan, unique
from resolve import resolve


SCHEMA = "wingless-art-library/1"
INPUTS = [Q / "images/aliases.jsonl", Q / "images/physical.jsonl", Q / "工作约定.md", ADMITTED, PROOF, SIGNED]
TOOLS = ["build.py", "gallery.py", "sources.py", "resolve.py", "verify.py", "query.py", "cg_admission.py",
         "local_calls.py"]
GUIDES = ["README.md", "接口.md", "compat/参考数据不能覆盖正式版.md"]
REFERENCE = "compat/gallery-catalog/index.json"


def json_line(value):
    return (compact(value) + "\n").encode()


def lines(rows):
    return b"".join(json_line(r) for r in rows)


def cell(data):
    if data is None:
        return ""
    if isinstance(data, bool):
        return "是" if data else "否"
    if isinstance(data, list):
        data = "、".join(str(x) for x in data) if all(isinstance(x, str) for x in data) else compact(data)
    if isinstance(data, dict):
        data = compact(data)
    value = str(data).replace("\t", " ").replace("\r", " ").replace("\n", " ")
    return "'" + value if value.lstrip().startswith(("=", "-", "+", "@")) else value


def tsv(rows, fields):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, delimiter="\t", lineterminator="\r\n")
    writer.writerow([name for _, name in fields])
    for row in rows:
        writer.writerow([cell(row[key]) for key, _ in fields])
    return stream.getvalue().encode("utf-8-sig")


COLUMNS = [
    ("key", "来源键"), ("label", "原标签"), ("old_kind", "原分类"), ("kind", "核定分类"),
    ("old_routes", "原人物标签"), ("personal_routes", "个人CG归属"), ("personal_basis", "个人CG依据"),
    ("personal_pending", "个人归属待核"), ("routes", "画中七人标签"), ("kind_changed", "分类纠正"),
    ("routes_changed", "鉴赏标签纠正"), ("routes_added", "为高清或现行补人物标签"),
    ("people", "出镜人"), ("primary", "主角"), ("companions", "同行"), ("person_count", "已知人数"),
    ("unidentified_count", "有据未具名人数"),
    ("person_count_is_lower_bound", "人数仅为下限"), ("reviewed_gallery", "旧成品已独审归属"),
    ("archival_gallery", "原作页导航"),
    ("multi", "多人"), ("personal_gallery", "原作个人鉴赏归属"), ("gallery_candidates", "原作鉴赏待核"),
    ("personal_gallery_selected", "本版原档直接归属"),
    ("story_routes", "剧情路线"), ("sources", "版本"),
    ("review", "待复核"), ("conflicts", "冲突"), ("pending", "未定原因"),
    ("preview_ok", "准许查图"), ("preview_reason", "查图判断"), ("age_gate", "联接分级"),
    ("trial_cg_admitted", "试演CG独立名单"), ("trial_excluded", "另核且明确不入试演"),
    ("selected_source", "实际选源"), ("selected_source_key", "选中原档键"), ("selected_gate", "选中原件分级"),
    ("source_keys", "关联原档键"), ("job_ids", "工单"), ("subtype", "用途细分"),
    ("compat_kind", "兼容分类"), ("compat_routes", "兼容标签"), ("compat_status", "兼容处理"),
    ("kind_via", "核定用途依据"), ("kind_confidence", "用途置信度"), ("cast_via", "核定人物依据"),
    ("cast_confidence", "人物置信度"), ("cast_flags", "人物核对标记"), ("reason", "判断说明"),
    ("evidence_rows", "证据行号"), ("sha256", "SHA256"), ("path", "原文件"),
]
CATALOG_COLUMNS = [
    ("id", "原鉴赏ID"), ("label", "原标签"), ("sources", "来源"), ("old_kind", "旧分类"),
    ("compat_kind", "参考分类"), ("old_routes", "原标签组"), ("compat_routes", "参考标签组"),
    ("compat_changed", "提交显示修正"), ("compat_status", "处理说明"), ("kind", "修正库分类"),
    ("personal_routes", "个人CG归属"), ("personal_basis", "个人CG依据"), ("personal_pending", "个人归属待核"),
    ("routes", "画中七人标签"), ("people", "已确认姓名"), ("personal_gallery", "原作个人鉴赏归属"),
    ("reviewed_gallery", "旧成品已独审归属"),
    ("archival_gallery", "原作页导航"),
    ("personal_gallery_selected", "本版原档直接归属"),
    ("gallery_candidates", "原作鉴赏待核"), ("gallery_group", "原收藏分组"),
    ("review", "待复核"), ("gallery_gate", "原分级"), ("age_gate", "联接分级"),
    ("gates", "原解锁标志"), ("visits", "原访问场次"), ("key", "来源键"),
]
DIFF_COLUMNS = [
    ("basis", "联接关系"), ("a", "甲来源键"), ("b", "乙来源键"), ("a_kind", "甲用途"), ("b_kind", "乙用途"),
    ("a_people", "甲出镜人"), ("b_people", "乙出镜人"), ("a_count", "甲已知人数"), ("b_count", "乙已知人数"),
    ("a_lower", "甲人数为下限"), ("b_lower", "乙人数为下限"),
    ("a_personal", "甲个人CG"), ("b_personal", "乙个人CG"), ("same_bytes", "文件相同"),
    ("note", "处理"), ("a_lines", "甲证据行号"), ("b_lines", "乙证据行号"),
]


def reviewed_legacy(gallery_rows):
    evidence = unique(HELD_PERSONAL)
    held = {r["key"]: r for r in gallery_rows
            if r["personal_pending"] and r["old_routes"] and r["old_routes"] != ["other"]}
    check(held.keys() == evidence.keys(), "legacy review coverage")
    for key, row in held.items():
        supplemental = evidence[key]
        check(all(supplemental[f] == row[f] for f in ("key", "label", "source_keys", "sha256", "old_routes"))
              and supplemental["review"] is True and supplemental["can_assign_personal"] is False
              and supplemental["can_identify_screen"] is False and not row["personal_routes"]
              and not row["compat_changed"] and row["old_routes"] == row["compat_routes"],
              (key, "unsupported inherited personal claim"))
        yield row | {"hold_reason": supplemental["reason"], "hold_evidence": supplemental["evidence"]}


def contrast(entries):
    """Record discrepancies only. Neither related keys nor repeated labels are merge evidence."""
    lookup = {r["key"]: r for r in entries}
    seen = set()
    for row in entries:
        for key in row["related_keys"]:
            other = lookup[key]
            pair = tuple(sorted([row["key"], other["key"]]))
            if pair in seen:
                continue
            seen.add(pair)
            same_bytes = row["sha256"] == other["sha256"]
            kind_diff = row["kind"] != other["kind"] and "uncertain" not in {row["kind"], other["kind"]}
            cast_diff = bool(row["cast_via"] and other["cast_via"] and set(row["people"]) != set(other["people"]))
            count_diff = (row["person_count"] is not None and other["person_count"] is not None
                          and (row["person_count"], row["person_count_is_lower_bound"])
                          != (other["person_count"], other["person_count_is_lower_bound"]))
            personal_diff = (not row["personal_pending"] and not other["personal_pending"]
                             and row["personal_routes"] != other["personal_routes"])
            if not (kind_diff or cast_diff or count_diff or personal_diff):
                continue
            yield {"basis": "同文件" if same_bytes else "有记录的来源联接", "a": row["key"], "b": key,
                   "a_kind": row["kind"], "b_kind": other["kind"],
                   "a_people": row["people"], "b_people": other["people"], "same_bytes": same_bytes,
                   "a_count": row["person_count"], "b_count": other["person_count"],
                   "a_lower": row["person_count_is_lower_bound"], "b_lower": other["person_count_is_lower_bound"],
                   "a_personal": row["personal_routes"], "b_personal": other["personal_routes"],
                   "a_lines": row["evidence_rows"], "b_lines": other["evidence_rows"],
                   "note": "同文件保留逐键判断，不继承姓名和准入" if same_bytes else "按对应原档和用途分别记录，不继承标签和准入"}


def labels(entries):
    # Search aid for homonyms only. Never used for classification or access.
    lookups = defaultdict(list)
    for row in entries:
        lookups[row["label"].casefold()].append(row)
    for _, batch in sorted(lookups.items()):
        if len(batch) < 2 or len({r["sha256"] for r in batch}) < 2:
            continue
        for i, first in enumerate(batch):
            for other in batch[i + 1:]:
                if first["sha256"] != other["sha256"] and other["key"] not in first["related_keys"]:
                    yield {"label": first["label"], "a": first["key"], "b": other["key"],
                           "a_sha": first["sha256"], "b_sha": other["sha256"],
                           "a_origins": first["source_keys"], "b_origins": other["source_keys"]}


def validate_physical(aliases, members):
    # Cross-check the already fingerprinted files and physical identities. No image decoding.
    physical = {}
    for _, raw in records(INPUTS[0]):
        for key in raw["keys"]:
            if key not in members:
                continue
            row = members[key]
            check(key not in physical and all(row[f] == raw[f] for f in ("path", "sha256", "bytes")),
                  ("physical alias mismatch", key))
            physical[key] = raw["physical_id"]
    check(members.keys() == physical.keys(), "missing physical file")
    identities = set(physical.values())
    meta = {r["physical_id"]: r for _, r in records(INPUTS[1]) if r["physical_id"] in identities}
    check(identities == meta.keys(), "missing physical metadata")
    for a in aliases:
        fid = physical[a["key"]]
        obj = meta[fid]
        file = ROOT / a["path"]
        st = file.lstat()
        actual = f"{st.st_dev:016x}:{st.st_ino:032x}"
        check(actual == fid and not file.is_symlink() and obj["sha256"] == a["sha256"]
              and st.st_size == obj["bytes"] and st.st_mtime_ns == obj["mtime_ns"],
              ("file identity has changed", a["key"]))
        a["physical_id"] = fid
    return len(identities)


def count(rows, field):
    return dict(sorted(Counter(r[field] for r in rows).items()))


def stats(rows):
    return {
        "keys": len(rows), "objects": len({r["sha256"] for r in rows}),
        "before": count(rows, "old_kind"), "after": count(rows, "kind"),
        "kind_confidence": count(rows, "kind_confidence"),
        "by_resolution": count(rows, "kind_via"), "by_cast_resolution": count(rows, "cast_via"),
        "review": sum(r["review"] for r in rows), "conflicts": sum(bool(r["conflicts"]) for r in rows),
        "pending": sum(bool(r["pending"]) for r in rows),
        "age_gate": count(rows, "age_gate"), "preview": sum(r["preview_ok"] for r in rows),
        "preview_objects": len({r["sha256"] for r in rows if r["preview_ok"]}),
        "preview_reason": count(rows, "preview_reason"),
        "changed": sum(r["changed"] for r in rows),
        "changed_objects": len({r["sha256"] for r in rows if r["changed"]}),
        "review_objects": len({r["sha256"] for r in rows if r["review"]}),
        "kind_unresolved": sum(r["kind"] == "uncertain" for r in rows),
        "cg_without_named_identity": sum(r["kind"] == "cg" and not r["people"] for r in rows),
        "partial_cast": sum(r["cast_via"].endswith("_partial") for r in rows),
        "with_unnamed": sum(bool(r["unidentified_count"]) for r in rows),
        "admitted_with_unnamed": sum(bool(r["unidentified_count"]) and r["preview_ok"] for r in rows),
        "review_reasons": dict(sorted(Counter(t for r in rows for t in r["pending"]).items())),
        "kind_changes": sum(r["kind_changed"] for r in rows),
        "by_kind_change": dict(sorted(Counter(r["old_kind"] + " -> " + r["kind"] for r in rows if r["kind_changed"]).items())),
        "gallery_route_changes": sum(r["routes_changed"] for r in rows),
        "other_route_additions": sum(r["routes_added"] for r in rows),
        "multi": sum(r["multi"] for r in rows), "multi_tag": sum(len(r["routes"]) > 1 for r in rows),
        "personal_cg": sum(bool(r["personal_routes"]) for r in rows),
        "personal_objects": len({r["sha256"] for r in rows if r["personal_routes"]}),
        "personal_by_basis": count(rows, "personal_basis"),
        "personal_by_character": dict(sorted(Counter(k for r in rows for k in r["personal_routes"]).items())),
        "personal_pending": sum(r["personal_pending"] for r in rows),
        "personal_multi_tag": sum(len(r["personal_routes"]) > 1 for r in rows),
        "old_personal_held": sum(bool(r["id"] and r["personal_pending"] and r["old_routes"]
                                      and r["old_routes"] != ["other"]) for r in rows),
        "companions_excluded": sum(bool(r["personal_basis"] in ("primary", "primary_non_hero")
                                      and set(r["routes"]) - {"other"} - set(r["personal_routes"])) for r in rows),
        "with_names": sum(bool(r["people"]) for r in rows),
        "with_named_primary": sum(bool(r["primary"]) for r in rows),
        "with_personal_gallery": sum(bool(r["personal_gallery"]) for r in rows),
        "with_personal_gallery_selected": sum(bool(r["personal_gallery_selected"]) for r in rows),
        "with_archival_gallery": sum(bool(r["archival_gallery"]) for r in rows),
        "with_reviewed_gallery": sum(bool(r["reviewed_gallery"]) for r in rows),
        "count_lower_bounds": sum(r["person_count_is_lower_bound"] for r in rows),
        "personal_gallery_counts": dict(sorted(Counter(t for r in rows for t in r["personal_gallery"]).items())),
    }


def compile_data():
    gallery = Gallery()
    stamps = {p: digest(p) for p in INPUTS}
    stamps.update({HERE / name: digest(HERE / name) for name in TOOLS + GUIDES})
    base = scan(gallery)
    tables, line_numbers, table_stamps = panels(base, gallery)
    stamps.update(table_stamps)
    entries, objects, aliases, reference, display = resolve(base, tables, line_numbers, gallery)
    cg_keys = unique(ADMITTED)
    for row in entries:
        row["trial_cg_admitted"] = row["key"] in cg_keys
    replay = gallery.replay(reference, display)
    physical_count = validate_physical(aliases, base)
    gallery_rows = [r for r in entries if r["id"]]
    differences, collisions = list(contrast(entries)), list(labels(entries))
    rating_diffs = [r for r in entries if (r["gallery_gate"] or r["selected_gate"]) != r["age_gate"]]
    changed = [row for row in gallery_rows if row["compat_changed"]]
    logical = sum(r["bytes"] for r in entries)
    unique_bytes = sum(r["bytes"] for r in objects)
    summary = {
        "schema": SCHEMA, "all": stats(entries), "cg_admission": compare(entries, tables["visual"]),
        "sources": {prefix: stats([r for r in entries if r["key"].startswith(prefix + ":")]) for prefix in COVERAGE},
        "physical": {"paths": len(entries), "physical_files": physical_count, "logical_bytes": logical,
                     "object_bytes": unique_bytes, "duplicate_keys": len(entries) - len(objects),
                     "duplicate_groups": sum(len(r["keys"]) > 1 for r in objects),
                     "logical_difference_bytes": logical - unique_bytes, "reclaimed_bytes": 0, "copied_images": 0},
        "reference": {
            "records": len(gallery_rows), "changed": len(changed),
            "kind_changes": sum(r["old_kind"] != r["compat_kind"] for r in changed),
            "route_changes": sum(r["old_routes"] != r["compat_routes"] for r in changed),
            "route_only": sum(r["old_kind"] == r["compat_kind"] for r in changed),
            "both": sum(r["old_kind"] != r["compat_kind"] and r["old_routes"] != r["compat_routes"] for r in changed),
            "kind_transitions": dict(sorted(Counter((r["old_kind"] + " -> " + r["compat_kind"]) for r in changed
                                                    if r["old_kind"] != r["compat_kind"]).items())),
            "after_kind": count(gallery_rows, "compat_kind"), "statuses": count(gallery_rows, "compat_status"),
            "groups": replay["original_groups"], "recalls": replay["reused_recalls"],
            "unsafe_if_regrouped_rows": replay["unsafe_if_regrouped_rows"],
        },
        "visual_rows": len(tables["visual"]),
        "visual_by_method": dict(sorted(Counter(r.get("inspection", "unknown") for r in tables["visual"].values()).items())),
        "not_admitted_after_visual": sum(r.get("preview_ok") is True and not v["preview_ok"]
                                         for v in entries if (r := tables["visual"].get(v["key"]))),
        "source_differences": len(differences), "unlinked_equal_label_pairs": len(collisions),
        "rating_differences": len(rating_diffs),
        "formal_all_ages_with_restricted_related_source": sum(r["gallery_gate"] == "all_ages"
                                                              and r["age_gate"] == "restricted" for r in gallery_rows),
    }
    rows_for_review = [r for r in entries if r["review"]]
    content = {
        "entries.jsonl": lines(entries), "objects.jsonl": lines(objects), "aliases.jsonl": lines(aliases),
        "display.json": json_line(display), REFERENCE: (compact(reference) + "\r\n").encode(),
        "纠错明细.tsv": tsv(entries, COLUMNS), "待复核.tsv": tsv(rows_for_review, COLUMNS),
        "鉴赏前后.tsv": tsv(gallery_rows, CATALOG_COLUMNS), "来源差异.tsv": tsv(differences, DIFF_COLUMNS),
        "旧个人标签待核.tsv": tsv(reviewed_legacy(gallery_rows), [
            ("label", "原标签"), ("sources", "版本"), ("old_routes", "旧个人标签"), ("compat_routes", "保留标签"),
            ("hold_reason", "补核结果"), ("hold_evidence", "补核证据"), ("source_keys", "原档键"),
            ("story_routes", "剧情路线"), ("key", "鉴赏键"), ("sha256", "SHA256")]),
        "分级差异.tsv": tsv(rating_diffs, [("key", "原键"), ("label", "原标签"), ("gallery_gate", "成品原分级"),
                                     ("selected_source_key", "实际选源"), ("selected_gate", "选中件分级"),
                                     ("age_gate", "联接分级"), ("visual_age_gate", "画面核准分级"),
                                     ("preview_ok", "准许查图"), ("preview_reason", "处理依据"),
                                     ("rating_hits", "受限命中"), ("review_labels", "原盘点标记")]),
        "同名异图.tsv": tsv(collisions, [("label", "同名标签"), ("a", "甲来源键"), ("b", "乙来源键"),
                                    ("a_sha", "甲文件SHA256"), ("b_sha", "乙文件SHA256"),
                                    ("a_origins", "甲原图键"), ("b_origins", "乙原图键")]),
        "consumer-replay.json": json_line(replay), "summary.json": json_line(summary),
    }
    from verify import check_bundle
    checks = check_bundle(content, gallery, tables)
    content["verification.json"] = json_line(checks)
    for p, expected in stamps.items():
        check(expected == digest(p), ("changed during build", rel(p)))
    inputs = {rel(p): d for p, d in (SOURCES | stamps).items()}
    manifest = {"schema": SCHEMA, "task": "WINGS-ART-01/library", "revision": "r01",
                "inputs": dict(sorted(inputs.items())),
                "outputs": {name: sha(blob) for name, blob in sorted(content.items())}}
    content["manifest.json"] = json_line(manifest)
    return content, summary


def publish(content, root, verify):
    # No arbitrary destinations, symlink redirects or replacement of existing files.
    check(root == HERE or root.parent == TEMP, root)
    check(root == root.resolve(), ("output redirected", root))
    pending = []
    for name, data in content.items():
        p = root / name
        check(p.is_relative_to(root) and p.resolve() == p, ("unsafe output", p))
        if p.exists():
            check(p.is_file() and p.read_bytes() == data, ("refusing to overwrite differing output", p))
        else:
            check(not verify, ("missing output", p))
            pending.append((p, data))
    for p, data in pending:
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("xb") as out:
            out.write(data)
        check(p.read_bytes() == data, ("write verification failure", p))
    return len(pending)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="require exact reproducibility of all frozen outputs")
    group.add_argument("--write", action="store_true", help="freeze verified files only if absent or identical")
    group.add_argument("--stage", metavar="TAG", help="preliminary output to the named isolated trial folder")
    args = parser.parse_args()
    root = HERE
    if args.stage is not None:
        check(re.fullmatch(r"[a-z][a-z0-9_-]{0,35}", args.stage), "invalid stage name")
        root = TEMP / args.stage
    content, summary = compile_data()
    wrote = publish(content, root, args.check)
    print(compact({"destination": rel(root), "manifest": sha(content["manifest.json"]), "written": wrote,
                   "counts": summary["all"], "reference": summary["reference"]}))


if __name__ == "__main__":
    main()
