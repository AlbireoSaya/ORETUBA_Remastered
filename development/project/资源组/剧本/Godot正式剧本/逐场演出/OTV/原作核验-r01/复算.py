"""Cross-check OTV original scene coordinates, admitted uses, and read-only media."""
import argparse
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3


HERE = Path(__file__).resolve().parent
OTV = HERE.parent
REPO = next(p for p in OTV.parents if (p / "AGENTS.md").is_file())
LIBRARY = OTV.parents[3] / "游戏资源库"
MEDIA = LIBRARY / "原始媒体"
RULES = LIBRARY / "收录范围"
INDEX = REPO / "工具/五源素材索引/asset-index.sqlite3"
RELEASE = "OTV-original-audit-r01"
SOURCE = "OTV"
WAIT_FIELDS = ("Wait", "FadeWait", "EndWait", "KeyWait", "NoWait")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def digest(path):
    with path.open("rb") as stream:
        result = sha256()
        while chunk := stream.read(1024 * 1024):
            result.update(chunk)
        return result.hexdigest()


def machine(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def emit(name, data, write):
    path = HERE / name
    encoded = data.encode("utf-8")
    if write:
        if path.exists():
            assert path.read_bytes() == encoded, ("existing frozen output changed", name)
        else:
            with path.open("xb") as stream:
                stream.write(encoded)
    else:
        assert path.read_bytes() == encoded, ("fixed output differs", name)
    return sha256(encoded).hexdigest()


def load_scope():
    scene_rules = {
        row["scene"]: row["use_policy"]
        for row in rows(RULES / "场景.jsonl")
        if row["source"] == SOURCE and row["status"] == "selected"
    }
    approved = {
        (row["scene"], row["site"]): row
        for row in rows(RULES / "用点.jsonl")
        if row["source"] == SOURCE and row["admit_assets"]
    }
    return scene_rules, approved


def load_index(scene_rules, approved):
    expected = {}
    with closing(sqlite3.connect(INDEX.as_uri() + "?mode=ro", uri=True)) as db:
        for use_id, scene, site, key, status, resolved in db.execute(
            "SELECT use_id,scene,site_json,asset_key,status,resolved "
            "FROM asset_use WHERE source=?",
            (SOURCE,),
        ):
            policy = scene_rules.get(scene)
            if policy is None:
                continue
            site = json.loads(site)
            selected = approved.get((scene, site))
            if policy == "site_only" and (
                not selected or (selected.get("asset_keys") and key not in selected["asset_keys"])
            ):
                continue
            expected[use_id] = (scene, site, key, status, bool(resolved))
        assets = {
            r[0]: r[1:]
            for r in db.execute(
                "SELECT asset_key,kind,raw_sha256,entity_id FROM asset WHERE source=?", (SOURCE,)
            )
        }
    return expected, assets


def audit_media(keys, assets):
    fixed = {r["asset_key"]: r for r in rows(OTV / "资源身份.jsonl")}
    assert keys == fixed.keys()
    manifest = {r["asset_key"]: r for r in rows(MEDIA / "manifest-OTV.jsonl")}
    kinds = Counter()
    blobs = {}
    entities = set()
    adapters = []
    for key in sorted(keys):
        kind, original_hash, entity = assets[key]
        identity = fixed[key]
        media = manifest[key]
        assert identity["kind"] == kind == media["kind"], key
        assert entity and original_hash, key
        assert identity["raw_sha256"] == original_hash == media["original_sha256"], key
        assert media["status"] == "available" and media["path"], key
        path = (MEDIA / media["path"]).resolve()
        assert path.is_relative_to(MEDIA.resolve()), key
        if path not in blobs:
            blobs[path] = (path.stat().st_size, digest(path))
        assert blobs[path] == (media["bytes"], media["sha256"]), key
        kinds[f"{kind}:{media['representation']}"] += 1
        entities.add(entity)
        if media.get("requires_format_adapter"):
            adapters.append(key)
    return {
        "native_keys": len(keys),
        "index_content_entities": len(entities),
        "paths_rehashed": len(blobs),
        "bytes_rehashed": sum(size for size, _ in blobs.values()),
        "original_media_representations": kinds,
        "format_adapter_keys": adapters,
    }


def audit_scenes(scene_rules, approved, expected, case_sites):
    seen_uses = set()
    seen_cases = set()
    seen_sites = set()
    keys = set()
    actual_scenes = {}
    op_counts = Counter()
    use_counts = Counter()
    dynamic_by_role = Counter()
    wait_hints = Counter()
    output = []
    original_checks = Counter()
    for entry in rows(OTV / "逐场索引.jsonl"):
        scene = entry["scene"]
        path = OTV / entry["path"]
        assert scene not in actual_scenes and digest(path) == entry["sha256"], scene
        assert digest(OTV / entry["readme"]) == entry["readme_sha256"], scene
        source = read(path)
        assert source["scene"] == scene and source["source"] == SOURCE, scene
        assert scene_rules[scene] == entry["use_policy"] == source["scope"]["use_policy"], scene
        actual_scenes[scene] = len(source["calls"])
        raw = (REPO / source["original_scene_reference"]["source_path"]).read_bytes()
        assert sha256(raw).hexdigest() == source["source_manifest"]["sha256"], scene
        assert len(raw) == source["source_manifest"]["bytes"], scene
        assert not source["unplaced_resources"], scene
        scene_sites = set()
        for call in source["calls"]:
            coordinate = call["coordinate"]
            task = coordinate["task"]
            start, end = coordinate["start"], coordinate["end"]
            native = call["operation"]["native"]
            site = coordinate["site"]
            assert 0 <= start < end <= len(raw) and start not in scene_sites, (scene, start)
            scene_sites.add(start)
            assert sha256(raw[start:end]).hexdigest() == coordinate["sha256"], (scene, start)
            if entry["use_policy"] == "site_only":
                permit = approved[scene, site]
                assert permit["offset"] == start, (scene, site)
                seen_sites.add((scene, site))
            op_counts[native] += 1
            original_checks["root_coordinates"] += 1
            original_checks["anchored_body_records"] += call["line_ref"] is not None
            for member in call["parameters"]["members"]:
                left, right = member["range"]
                assert start <= left < right <= end, (scene, task, member["name"])
                assert sha256(raw[left:right]).hexdigest() == member["sha256"], (scene, task)
                original_checks["member_coordinates"] += 1
            role_counts = Counter()
            use_ids = []
            for ref in call["resources"]:
                use_id = ref["use_id"]
                assert use_id not in seen_uses and ref["source"] == SOURCE, (scene, task, use_id)
                assert expected[use_id] == (
                    scene, ref["site"], ref["asset_key"], ref["status"], bool(ref["resolved"])
                ), (scene, task, use_id)
                seen_uses.add(use_id)
                use_ids.append(use_id)
                use_class = ref["binding"]["use_class"]
                use_counts[f"{ref['status']}:{use_class}"] += 1
                role_counts[use_class] += 1
                if ref["asset_key"] is None:
                    assert ref["status"] == "dynamic", (scene, task, use_id)
                    dynamic_by_role[ref["role"]] += 1
                else:
                    keys.add(ref["asset_key"])
            parameters = call["parameters"]["values"]
            wait_fields = {name: parameters[name] for name in WAIT_FIELDS if name in parameters}
            hint = call["timing"]["host_wait"]
            if not wait_fields and hint is not None:
                wait_hints[f"{native}:{hint}"] += 1
            line = call["line_ref"]
            linked_cases = case_sites.get((scene, task, start), [])
            seen_cases.update((case, scene, task, start) for case in linked_cases)
            output.append({
                "scene": scene, "source": SOURCE, "task": task, "byte": [start, end],
                "source_line": coordinate["line"], "site": site, "sha256": coordinate["sha256"],
                "native": native, "parent": coordinate["parent"], "group": call["operation"]["family"],
                "source_wait_fields": wait_fields, "r01_dispatch_wait_hint": hint,
                "body_anchor_hash": line["jp_sha256"] if line is not None else None,
                "use_ids": use_ids, "use_classes": role_counts, "observation_cases": linked_cases,
            })
        assert actual_scenes[scene] == entry["counts"]["calls"], scene
    assert actual_scenes.keys() == scene_rules.keys()
    assert seen_uses == expected.keys()
    assert seen_sites == approved.keys()
    assert seen_cases == {
        (case, scene, task, start)
        for (scene, task, start), cases in case_sites.items() for case in cases
    }
    return output, keys, {
        "scenes": actual_scenes,
        "checked": original_checks,
        "native_types": op_counts,
        "use_count": len(seen_uses),
        "use_classes": use_counts,
        "dynamic_roles": dynamic_by_role,
        "r01_wait_hints_without_explicit_wait_fields": wait_hints,
    }


def load_cases():
    cases = read(HERE / "重点观察.json")
    site_index = {}
    seen = set()
    for case in cases:
        assert case["id"] not in seen and case["anchors"], case["id"]
        seen.add(case["id"])
        for anchor in case["anchors"]:
            key = (anchor["scene"], anchor["task"], anchor["start"])
            site_index.setdefault(key, []).append(case["id"])
        for evidence in case["evidence"]:
            path = Path(evidence)
            assert (path if path.is_absolute() else REPO / path).is_file(), evidence
    return cases, site_index


def render_observations(cases):
    lines = [
        "# OTV 原作演出重点观察",
        "",
        "这些案例用于复看原作。用场名、Task 和 CP932 字节起点定位现场窗口。"
        "受控样本的结论只覆盖注明的条件。",
    ]
    for case in cases:
        anchors = "、".join(f"{item['scene']} {item['task']}@{item['start']}"
                           for item in case["anchors"])
        lines.extend(["", f"## {case['id']} {case['title']}", "", f"**原位** {anchors}"])
        for section, label in (
            ("precondition", "入口"),
            ("observed", "同版证据"),
            ("onsite", "现场看听"),
        ):
            lines.extend(["", f"**{label}** {case[section]}"])
        evidence = [f"[{Path(p).name}](<{Path(p).as_posix()}>)" if Path(p).is_absolute()
                    else f"[{Path(p).name}](<{(REPO / p).as_posix()}>)" for p in case["evidence"]]
        lines.extend(["", " · ".join(evidence)])
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Create missing fixed outputs")
    args = parser.parse_args()
    inputs = [
        INDEX, RULES / "场景.jsonl", RULES / "用点.jsonl", OTV / "摘要.json",
        OTV / "逐场索引.jsonl", OTV / "资源身份.jsonl", MEDIA / "manifest-OTV.jsonl",
        HERE / "复算.py", HERE / "重点观察.json",
    ]
    scene_rules, approved = load_scope()
    expected, assets = load_index(scene_rules, approved)
    cases, case_sites = load_cases()
    records, keys, summary = audit_scenes(scene_rules, approved, expected, case_sites)
    media = audit_media(keys, assets)
    result = {
        "release": RELEASE,
        "source": SOURCE,
        "baseline": read(OTV / "摘要.json")["release"],
        "evidence_scope": "original_bytes_scope_join_existing_media_hashes_reviewed_samples",
        "retail_session_observed_in_this_package": False,
        "summary": summary,
        "media": media,
        "inputs": {p.relative_to(REPO).as_posix(): digest(p) for p in inputs},
        "outputs": {
            "原位核验.jsonl": emit("原位核验.jsonl",
                                   "".join(machine(r) + "\n" for r in records), args.write),
            "重点观察.md": emit("重点观察.md", render_observations(cases), args.write),
        },
    }
    result_digest = emit("回执.json", machine(result) + "\n", args.write)
    print(machine({"release": RELEASE, "receipt_sha256": result_digest, "media": media,
                   "scenes": len(summary["scenes"]), "uses": summary["use_count"],
                   "checked": summary["checked"]}))


if __name__ == "__main__":
    main()
