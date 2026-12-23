"""Offline checks for a complete candidate, including rejection tests. No player or media I/O."""
from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
import csv
import io

from gallery import (ORDER, NAMES, SUPPORTED, check, compact, group, legal_routes, parse)
from local_calls import PLACEMENT, placements
from resolve import people_conflict, proof_status
from sources import validate_panel


def rejected(name, fn, names):
    try:
        fn()
    except (ValueError, KeyError, TypeError):
        names.append(name)
        return
    raise ValueError(("unexpectedly accepted fault", name))


def read_rows(blob):
    for raw in blob.splitlines():
        yield parse(raw)


def index(blob, attr):
    rows = {}
    for r in read_rows(blob):
        check(r[attr] not in rows, ("duplicate output", r[attr]))
        rows[r[attr]] = r
    return rows


def test_errors(gallery, tables, reference, display, rows):
    names = []
    complete = {"people": ["A", "B"], "person_count": 2}
    partial = {"people": ["A"], "person_count": 2}
    check(not people_conflict([complete, partial]) and partial["people"] == ["A"], "compatible partial cast")
    check(not people_conflict([complete, {"people": ["A"], "person_count": 1, "person_count_is_lower_bound": True}]),
          "compatible lower bound")
    check(people_conflict([complete, {"people": ["A", "C"], "person_count": 2}]), "conflicting complete casts")
    check(people_conflict([complete, {"people": ["A"], "person_count": 1}]), "conflicting headcounts")
    names.extend(["different_complete_casts", "different_alias_counts"])
    rejected("duplicate_json_property", lambda: parse('{"kind":"cg","kind":"cutin"}'), names)
    bad = deepcopy(reference)
    for mutation, field, value in [
        ("id", "id", "picture:replacement"), ("gate", "gates", [["ot_flags", 1]]),
        ("visit", "visits", []), ("image", "image", {}), ("source", "sources", []),
        ("label", "label", "replacement"), ("misordered_routes", "routes", ["ai", "kyo"]),
        ("duplicate_route", "routes", ["ai", "ai"]), ("unknown_route", "routes", ["???"]),
        ("unsupported_kind", "kind", "other"), ("mixed_other", "routes", ["asuka", "other"]),
        ("extra_field", "_extra", 1),
    ]:
        bad["pictures"][0] = reference["pictures"][0] | {field: value}
        rejected(mutation, lambda: gallery.validate(bad, display), names)
    bad["pictures"][:2] = reference["pictures"][:2][::-1]
    rejected("order", lambda: gallery.validate(bad, display), names)
    bad["pictures"] = reference["pictures"]
    bad["recalls"][0]["id"] = "recall:changed"
    rejected("recalls", lambda: gallery.validate(bad, display), names)
    bad = deepcopy(reference)
    for pos, row in enumerate(bad["pictures"]):
        if row["id"] == gallery.coda_id:
            row["kind"] = "cutin"
            break
    changed = {r["id"]: {"kind": r["kind"], "routes": r["routes"]} for r in bad["pictures"]
               if r != gallery.by_id[r["id"]]}
    rejected("lost_runtime_coda", lambda: gallery.validate(bad, display | {"pictures": changed}), names)
    rejected("wrong_catalog_pin", lambda: gallery.validate(reference, display | {"catalog_sha256": "0" * 64}), names)
    rejected("foreign_picture_key", lambda: gallery.validate(reference, display | {
        "pictures": display["pictures"] | {"unknown": {"kind": "cutin", "routes": []}}}), names)
    # A real admitted item is necessary to exercise rejection against a valid positive case.
    admitted = [k for k, r in rows.items() if r["preview_ok"]]
    check(admitted, "no positive preview case")
    key = admitted[0]
    v = tables["visual"][key]
    original = rows[key]
    link = tables["links"][key]
    for field, value in (("path", "elsewhere.png"), ("sha256", "0" * 64), ("preview_ok", 1), ("review", 0)):
        rejected("invalid_visual_" + field, lambda: validate_panel("visual", v | {field: value}, original, gallery), names)
    seen = {}
    for candidate in rows.values():
        file_sha = candidate["sha256"]
        if file_sha in seen:
            other = seen[file_sha]
            check(other["path"] != candidate["path"], "alias fixture did not distinguish paths")
            transplanted = v | {"key": candidate["key"], "sha256": file_sha, "path": other["path"]}
            rejected("same_sha_wrong_alias", lambda: validate_panel("visual", transplanted, candidate, gallery), names)
            break
        seen[file_sha] = candidate
    check("same_sha_wrong_alias" in names, "no byte-identical aliases tested")
    non_gallery = next(k for k in admitted if k.startswith("h:") and rows[k]["kind"] == "cg"
                       and rows[k]["selected_gallery_keys"])
    hd_visual = tables["visual"][non_gallery]
    wrong_selection = hd_visual | {"age_evidence": hd_visual["age_evidence"] | {"selected_source_key": "another:version"}}
    check(proof_status(non_gallery, tables["links"][non_gallery], wrong_selection, gallery, tables["links"]),
          "accepted a different selected source")
    names.append("wrong_selected_version")
    wrong_job = hd_visual | {"age_evidence": hd_visual["age_evidence"] | {"selected_art_id": "unrelated"}}
    check(proof_status(non_gallery, tables["links"][non_gallery], wrong_job, gallery, tables["links"]),
          "accepted a different selected job")
    names.append("wrong_selected_job")
    for reason, foreign, fields in [
        ("unlinked_safe_picture", non_gallery, {"related_keys": []}),
        ("missing_selected_proof", non_gallery, {"selected_gallery_keys": []}),
    ]:
        witness = tables["visual"][foreign]
        check(proof_status(foreign, tables["links"][foreign] | fields, witness, gallery, tables["links"]),
              ("accepted unrelated proof", reason))
        names.append(reason)
    for reason, predicate, fields in [
        ("wrong_independent_image", lambda a: a.get("exception") == "independent_original_inspection",
         {"inspected_sha256": "0" * 64}),
        ("wrong_independent_original", lambda a: a.get("exception") == "independent_original_inspection",
         {"original_picture_sha256": "0" * 64}),
        ("wrong_native_pixels", lambda a: bool(a.get("native_identity")), {"native_identity": "rgba8:other"}),
        ("wrong_archive_call", lambda a: bool(a.get("gallery_call_row")), {"gallery_call_row": -1}),
        ("wrong_selected_scene", lambda a: bool(a.get("selected_scene")), {"selected_scene": "no:such:scene"}),
    ]:
        match = next(k for k in admitted if not k.startswith("g:") and predicate(rows[k]["age_evidence"])
                     and (reason != "wrong_native_pixels" or not rows[k]["selected_gallery_keys"]))
        failed = tables["visual"][match] | {"age_evidence": rows[match]["age_evidence"] | fields}
        check(proof_status(match, tables["links"][match], failed, gallery, tables["links"]),
              ("accepted invalid proof", reason))
        names.append(reason)
    for reason, l, image in [
        ("missing_visual", link, None), ("no_explicit_permission", link, v | {"preview_ok": False}),
        ("unreviewed", link, v | {"review": True}), ("unknown_visual_rating", link, v | {"age_gate": "unknown"}),
        ("restricted_source", link | {"age_gate": "restricted"}, v),
        ("restricted_selected_version", link | {"selected_gate": "restricted"}, v),
        ("wrong_source_job", link, v | {"age_evidence": v["age_evidence"] | {"art_id": "absent"}}),
        ("wrong_context", link, v | {"age_evidence": v["age_evidence"] | {"context_scene": "absent"}}),
        ("conflicted_legacy_rating", link | {"review_labels": {"proof": "边界或待判"}}, v),
        ("missing_positive_proof", link | {"age_gate": "unknown"}, v | {"age_evidence": {}}),
        ("wrong_scene", link, v | {"age_evidence": v["age_evidence"] | {"scene": "not:a:scene"}}),
    ]:
        check(proof_status(key, l, image, gallery, tables["links"]), ("unsafe approval", reason))
        names.append(reason)
    local = [k for k in admitted if rows[k]["age_evidence"].get("exception") == PLACEMENT]
    check(set(local) <= {r["key"] for r in placements()["targets"]}, "unexpected local approval")
    for item in local:
        source = tables["links"][item]
        actual = tables["visual"][item]
        age = actual["age_evidence"]
        for attack, broken in [
            ("removed_trial_exclusion", actual | {"trial_excluded": False}),
            ("changed_local_asset", actual | {"sha256": "0" * 64}),
            ("other_local_role", actual | {"kind": "cg"}),
            ("removed_local_exception", actual | {"age_evidence": age | {"exception": ""}}),
            ("unrelated_local_site", actual | {"age_evidence": age | {
                "window": age["window"] | {"native_sites": [19425, 26823]}}}),
            ("before_local_resume", actual | {"age_evidence": age | {
                "window": age["window"] | {"execution_steps": [179, 271]}}}),
        ]:
            check(proof_status(item, source, broken, gallery, tables["links"]), (item, attack))
            names.append("local_" + item[0] + "_" + attack)
    return names


def sample_roles(entries):
    # These are regression tests by original picture ID, never classification rules.
    cases = [
        ("800x600:71896a1c4dc519ce7ddef9d4e7997627dbaeae43d2a105c5bafa248e5367a0ca",
         "OT", "KOB18B", "cutin", ["kobato"], [], [], 1),
        ("800x600:c22c76a28e63b14958533010b43aac1a6f0439c28f71eacdfd86f2ca5ff90f14",
         "OT", "KOB18C", "cutin", ["kobato"], [], [], 0),
        ("800x600:dfb774523545903c3e428404a1ab4f08ae0bd009d6582d613d099ba10ecd9da0",
         "OT", "NAR07", "cg", ["naru"], ["naru", "ai"], ["naru", "ai"], 3),
        ("800x600:a928b52d5211777980af79723700aad42f1d15e8edc4cb0256a54c7c51d9fcb5",
         "OTA", "MIS63", "cg", [], ["misaki", "hiyoko"], ["misaki", "hiyoko"], 3),
        ("800x600:1fb6f56e0e8031af084b2e3cde318fe55483a2d6e7bb969638cc6c5169ec50d0",
         "OTA", "ASU71", "cg", ["asuka"], [], ["asuka"], None),
        ("967x725:a9abde840f5bcb2edfd98a8d8a876be9f88f40ae2d3afd35c665834799762cc0",
         "OTV", "ASU71", "cg", ["asuka"], ["asuka", "kyo"], ["asuka"], 3),
    ]
    result = {}
    for item, version, name, kind, archive, shown, personal, count in cases:
        row = entries["g:picture:" + item]
        check(row["sources"] == [version] and row["label"] == name and row["kind"] == row["compat_kind"] == kind
              and row["archival_gallery"] == archive and row["routes"] == shown
              and row["personal_routes"] == row["compat_routes"] == personal
              and row["person_count"] == count, ("classification regression", version, name))
        result[version + "/" + name] = {f: row[f] for f in
                                      ("key", "kind", "archival_gallery", "routes", "personal_routes",
                                       "people", "primary", "person_count", "personal_basis", "story_routes")}
    return result


def check_bundle(content, gallery, tables):
    reference = parse(content["compat/gallery-catalog/index.json"])
    display = parse(content["display.json"])
    check(content["display.json"] == (compact(display) + "\n").encode() and len(content["display.json"]) <= 262144,
          "invalid display transport")
    check(content["compat/gallery-catalog/index.json"] == (compact(reference) + "\r\n").encode(),
          "invalid reference transport")
    gallery.validate(reference, display)
    entries = index(content["entries.jsonl"], "key")
    aliases = index(content["aliases.jsonl"], "key")
    objects = index(content["objects.jsonl"], "sha256")
    check(len(entries) == len(aliases) == 3542 and len(objects) == 3509, "catalog coverage")
    check(entries.keys() == aliases.keys() == tables["links"].keys(), "alias key set")
    check([r["id"] for r in entries.values() if r["id"]] == [r["id"] for r in gallery.rows], "g source order")
    check(group(gallery.rows[0]) == 'group:["cg","ORE01",["NP"],[1280.0,720.0],["asuka"]]', "runtime favourite key")
    indexes = defaultdict(list)
    expected_changes = {}
    multi, admitted = 0, 0
    for k, row in entries.items():
        alias = aliases[k]
        source = tables["links"][k]
        for f in ("key", "path", "sha256", "label"):
            check(row[f] == source[f] == alias[f], (k, f))
        for f in ("width", "height", "bytes", "old_kind", "old_routes", "visits", "sources", "source_keys", "related_keys"):
            check(row[f] == source[f], (k, f))
        for f in ("personal_gallery", "personal_gallery_selected", "reviewed_gallery", "gallery_candidates",
                  "gallery_evidence", "native_gallery", "candidate_evidence", "archival_gallery", "personal_routes",
                  "personal_basis"):
            check(row[f] == tables["cast"][k].get(f, []), (k, "native gallery field changed", f))
        if row["personal_routes"]:
            check(row["kind"] == "cg" and not row["personal_pending"], (k, "unconfirmed personal tag"))
            if row["primary"]:
                check(row["personal_routes"] == [r for r in ORDER if NAMES[r] in row["primary"]],
                      (k, "wrong principal"))
            check(not any(NAMES[r] in row["companions"] for r in row["personal_routes"]),
                  (k, "companion leaked into personal CG"))
        check(alias["id"] == row["id"] and alias["gallery_group"] == row["gallery_group"], (k, "alias identity"))
        check(row["review"] is bool(row["pending"] or row["conflicts"]), (k, "review"))
        check(all(type(row[f]) is bool for f in ("preview_ok", "changed", "compat_changed", "multi")), (k, "flags"))
        check(row["multi"] == (max(len(row["people"]), row["person_count"] or 0) > 1), (k, "multi"))
        unknown = None if row["person_count"] is None else row["person_count"] - len(row["people"])
        check(unknown == row["unidentified_count"] and (unknown is None or unknown >= 0), (k, "person counts"))
        check(set(row["primary"]) <= set(row["people"]) and
              set(row["companions"]) == set(row["people"]) - set(row["primary"]), (k, "unrecognised companion"))
        if row["kind"] != "cg":
            check(not row["routes"], (k, "personal tag outside CG"))
        if row["routes"] and row["routes"] != ["other"]:
            check(row["routes"] == [r for r in ORDER if NAMES[r] in row["people"]], (k, "named routes"))
        if len(row["routes"]) > 1:
            check(row["multi"], (k, "multi-route single"))
            multi += 1
        if row["preview_ok"]:
            v = tables["visual"][k]
            check(not unknown or v.get("unidentified_count") == unknown, (k, "unconfirmed unnamed count"))
            check(row["person_count_is_lower_bound"] == v.get("person_count_is_lower_bound", False),
                  (k, "visual count precision"))
            check(v.get("preview_ok") is True and v["review"] is False and not row["review"]
                  and "restricted" not in (row["age_gate"], row["selected_gate"], row["gallery_gate"])
                  and v["age_gate"] == "all_ages" and row["kind"] != "uncertain"
                  and all(row[f] == v[f] for f in ("key", "path", "sha256", "kind"))
                  and not proof_status(k, source, v, gallery, tables["links"]), (k, "no positive evidence"))
            admitted += 1
        check(row["trial_excluded"] is tables["visual"].get(k, {}).get("trial_excluded", False),
              (k, "lost individual trial exclusion"))
        check(row["trial_cg_admitted"] is (k.startswith(("a:", "h:")) and row["kind"] == "cg"
                                          and row["preview_ok"] and not row["trial_excluded"]),
              (k, "trial approval drift"))
        if row["id"]:
            original = gallery.by_id[row["id"]]
            check(row["gallery_group"] == group(original) and row["gates"] == original["gates"], (k, "permissions"))
            if row["compat_changed"]:
                check(not row["conflicts"] and row["kind"] in SUPPORTED and row["kind_via"] in ("visual", "kinds")
                      and legal_routes(row["compat_routes"], row["compat_kind"]), (k, "weak display correction"))
                if row["compat_routes"] and row["compat_routes"] not in (["other"], original["routes"]):
                    check(row["compat_routes"] == row["personal_routes"] and not row["personal_pending"],
                          (k, "weak personal correction"))
                expected_changes[row["id"]] = {"kind": row["compat_kind"], "routes": row["compat_routes"]}
        indexes[row["sha256"]].append(k)
    check(expected_changes == display["pictures"], "display/key coverage mismatch")
    check(indexes.keys() == objects.keys(), "object keys")
    for digest, keys in indexes.items():
        obj = objects[digest]
        check(keys == obj["keys"] and obj["canonical_path"] == entries[keys[0]]["path"], (digest, "canonical"))
        check(obj["preview_keys"] == [k for k in keys if entries[k]["preview_ok"]], (digest, "wrong permission union"))
        for k in keys:
            check(aliases[k]["canonical_path"] == obj["canonical_path"] and aliases[k]["canonical_key"] == keys[0]
                  and aliases[k]["alias_count"] == len(keys) and all(
                      entries[k][f] == obj[f] for f in ("bytes", "width", "height")), (k, "wrong alias"))
    tsv_counts = {}
    for name, size in [("纠错明细.tsv", len(entries)), ("待复核.tsv", sum(r["review"] for r in entries.values())),
                       ("鉴赏前后.tsv", len(gallery.rows)), ("旧个人标签待核.tsv", 35)]:
        reader = csv.reader(io.StringIO(content[name].decode("utf-8-sig"), newline=""), delimiter="\t")
        header = next(reader)
        data = list(reader)
        check(len(data) == size and all(len(r) == len(header) for r in data), (name, "bad tabular data"))
        tsv_counts[name] = size
    negatives = test_errors(gallery, tables, reference, display, entries)
    return {"schema": "wingless-art-library-verification/1", "keys": len(entries),
            "objects": len(objects), "aliases": len(aliases), "preview_keys": admitted, "multi_tag_keys": multi,
            "display_delta": len(expected_changes), "unchanged_fields": ["id", "image", "label", "gates", "visits", "sources"],
            "trial_cg_keys": sum(r["trial_cg_admitted"] for r in entries.values()),
            "local_post_resume_keys": [k for k, r in entries.items()
                                       if r["preview_ok"] and r["age_evidence"].get("exception") == PLACEMENT],
            "role_examples": sample_roles(entries),
            "recalls": len(reference["recalls"]), "tsv_rows": tsv_counts, "rejected_faults": negatives}
