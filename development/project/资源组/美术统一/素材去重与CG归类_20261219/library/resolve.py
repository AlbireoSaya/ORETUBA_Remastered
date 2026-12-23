"""Resolve only evidence scoped to the same original key. No filename or route heuristics."""
from __future__ import annotations

from collections import defaultdict

from gallery import DISPLAY_SCHEMA, NAMES, ORDER, PIN, SUPPORTED, check, group, legal_routes
from local_calls import PLACEMENT, specific_call


def confident(row):
    return row["confidence"] == "high" and row["review"] is False and bool(row["evidence"])


def people_conflict(witnesses):
    """Partial names are compatible when they fit the same confirmed headcount.

    Never infer a missing name from an alias. Two different complete lists, different
    exact counts, or a union larger than the reported count do conflict.
    """
    counts = {r["person_count"] for r in witnesses
              if r.get("person_count") is not None and not r.get("person_count_is_lower_bound")}
    minimum = max((r.get("person_count") or 0 for r in witnesses), default=0)
    names = {p for r in witnesses for p in r["people"]}
    if len(counts) > 1 or (counts and max(minimum, len(names)) > min(counts)):
        return True
    if not counts and not minimum:
        known = {frozenset(r["people"]) for r in witnesses if r["people"]}
        return any(not (a <= b or b <= a) for a in known for b in known)
    return False


def proof_status(key, link, visual, gallery, links):
    """Classifying a known item and granting a preview are deliberately independent decisions."""
    if "restricted" in (link["age_gate"], link.get("gallery_gate"), link.get("selected_gate")) or link.get("rating_hits"):
        return "来源明确受限"
    if set(link.get("review_labels", {}).values()) & {"边界或待判", "同段剧情或同构图差分", "画面可确认 H"}:
        return "旧盘点有明确分级疑问"
    if key.startswith("g:") and key[2:] not in gallery.safe:
        return "正式分级未允许该鉴赏键"
    if not visual:
        return "缺逐键画面复核"
    if visual["review"] is not False:
        return "画面或身份待复核"
    if visual.get("preview_ok") is not True:
        return "未逐键授权预览"
    if visual.get("age_gate") != "all_ages" or not visual["evidence"]:
        return "无明确全年龄画面证据"
    # A missing legacy age annotation can be filled only by concrete, independent evidence.
    age = visual.get("age_evidence")
    if not isinstance(age, dict):
        return "无逐项分级依据"
    pic, scene = age.get("picture"), age.get("scene")
    if pic not in gallery.safe or (key.startswith("g:") and pic != key[2:]):
        return "无法核对全年龄原鉴赏身份"
    gallery_key = "g:" + pic
    if gallery_key != key and gallery_key not in link["related_keys"]:
        return "全年龄原鉴赏与选用件无直接来源证据"
    original = links[gallery_key]
    local = specific_call(key, link, visual, gallery)
    if age.get("exception") == PLACEMENT and not local:
        return "局部位置证据与本键或原调用不符"
    if not scene or scene not in gallery.by_id[pic]["visits"] or (scene in gallery.rating["scenes"] and not local):
        return "无法核对全年龄访问场次"
    if age.get("context_picture") or age.get("context_scene"):
        context_id, context = age.get("context_picture", pic), age.get("context_scene")
        if (context_id not in gallery.safe or context not in gallery.by_id[context_id]["visits"]
                or (context_id != pic and "g:" + context_id not in link["related_keys"])
                or context in gallery.rating["scenes"]):
            return "补充场次与原鉴赏分级不符"
    if age.get("art_id") and not all(age["art_id"] in item["job_ids"] for item in (link, original)):
        return "原图工单与证据不一致"
    if age.get("selected_art_id") and (key.startswith("g:") or age["selected_art_id"] not in link["job_ids"]):
        return "选用件独立工单与证据不一致"
    source = age.get("source_key")
    if source and source not in link["source_keys"]:
        return "场次证据与原图键不一致"
    original_source = age.get("gallery_source_key", source)
    original_call = age.get("gallery_call_row", age.get("call_row"))
    if original_source and original_source not in original["source_keys"]:
        return "鉴赏原件与调用源不一致"
    if original_call is not None and (type(original_call) is not int or original_call not in original["call_rows"]):
        return "鉴赏原件的调用记录不一致"
    has_call = (source in link["source_keys"] and type(age.get("call_row")) is int
                and age["call_row"] in link.get("call_rows", []))
    if age.get("call_row") is not None and not has_call:
        return "选用件的调用记录不一致"
    if not key.startswith("g:"):
        previously_selected = link.get("selected_source_key")
        identified = age.get("selected_source_key", source)
        if not previously_selected or identified != previously_selected:
            return "无法核对实际选用版本"
        selected_scene = age.get("selected_scene")
        if selected_scene and (selected_scene not in link["visits"]
                               or (selected_scene in gallery.rating["scenes"] and not local)):
            return "无法核对选用件的全年龄场次"
        if gallery_key not in link["selected_gallery_keys"]:
            # Same job alone does not establish that an alternate port was checked.
            _, dimensions, pixels = pic.split(":")
            identical = (has_call and age.get("gallery_call_row") is not None
                         and age.get("native_identity") == f"rgba8:{dimensions}:1:{pixels}")
            inspected = (age.get("exception") == "independent_original_inspection" and age.get("selected_visual")
                         and age.get("inspected_sha256") == link["sha256"]
                         and age.get("original_picture_sha256") == original["sha256"]
                         and age.get("selected_source") == link["selected_source"])
            if not (identical or inspected):
                return "选用版本缺独立实图或原画像素同一证据"
    if not (age.get("art_id") or has_call) or not visual.get("inspection"):
        return "缺具体图像身份或目视证据"
    if set(link["source_keys"]) & set(gallery.rating["gallery_assets"]):
        return "原图键命中受限资源"
    return ""


def choose(key, source, tables, lines, gallery):
    link, kind, cast = (tables[name][key] for name in ("links", "kinds", "cast"))
    visual = tables["visual"].get(key)
    old = gallery.by_id[key[2:]] if key.startswith("g:") else None
    old_kind, old_routes = source["old_kind"], source["old_routes"]
    conflicts = []
    blockers = []
    # Partial judgements are retained as proposals only. A verified visual observation
    # can resolve a tentative upstream row but cannot silently overrule a firm conflict.
    k_ok = confident(kind) and kind["kind"] != "uncertain"
    c_ok = confident(cast) and cast.get("basis") != "not_personal_cg"
    direct = bool(visual and not visual["review"] and visual["evidence"] and visual["kind"] != "uncertain")
    if direct and k_ok and visual["kind"] != kind["kind"]:
        conflicts.append("用途核对与画面复核不一致")
        k_ok = False
    use = "uncertain"
    kind_via = ""
    if direct and not conflicts:
        use = visual["kind"]
        kind_via = "visual"
    elif k_ok:
        use = kind["kind"]
        kind_via = "kinds"
    elif (key.startswith("h:") and kind["kind"] in ("cutin", "background") and kind["confidence"] == "medium"
          and not kind["review"] and kind["evidence"]
          and link.get("link_status") == "legacy_only"):
        # The older catalogue, layout and comparison records establish purpose only.
        # They do not supply a visual approval or a personal identity.
        use, kind_via = kind["kind"], "kinds_legacy"
    if use == "uncertain":
        blockers.append("用途未定")
    if cast["kind"] != use and use != "uncertain":
        conflicts.append("人物核对与用途版本不一致")
    personal = cast["personal_routes"] if use == "cg" else []
    basis = cast["personal_basis"] if use == "cg" else "not_cg"
    if basis == "conflicting":
        conflicts.append("不同原版的人物或构图记录有异，个人归属待核")
    if visual and visual["review"] and visual["kind"] not in ("uncertain", use):
        conflicts.append("画面有待核的异议")
        use, kind_via = "uncertain", ""
    if direct and c_ok and people_conflict([cast, visual]):
        conflicts.append("出镜人证据不一致")
        c_ok = False
    witness, cast_via = None, ""
    if direct and "出镜人证据不一致" not in conflicts:
        witness, cast_via = visual, "visual"
    elif visual and visual["review"] and visual["people"] and visual["evidence"]:
        # On partial observations only the named subset is confirmed. It is
        # searchable in the work library, never used as preview permission.
        witness, cast_via = visual, "visual_partial"
    elif c_ok:
        witness, cast_via = cast, "cast"
    elif (cast["confidence"] == "medium" and cast["people"] and cast["evidence"] and cast["review"]
          and cast.get("basis") in {"direct", "same_source", "approved_composition"}):
        witness, cast_via = cast, "cast_partial"
        blockers.append("部分人物已确认，完整人名待核")
    people = list(witness["people"]) if witness else []
    primary = list(witness["primary"]) if witness else []
    count = witness.get("person_count") if witness else None
    lower_bound = witness.get("person_count_is_lower_bound", False) if witness else False
    if count is None and visual and type(visual.get("person_count")) is int:
        count = visual["person_count"]
        lower_bound = visual.get("person_count_is_lower_bound", False)
    # Keep known count when some secondary identities remain pending.
    if count is None and type(cast.get("person_count")) is int:
        count = cast["person_count"]
        lower_bound = cast.get("person_count_is_lower_bound", False)
    if count is not None and count < len(people):
        conflicts.append("人数与已确认姓名数量不一致")
        count, lower_bound = None, False
    if visual and visual["review"]:
        blockers.append("画面待复核")
    routes = []
    if use == "cg":
        if witness:
            expected = [r for r in ORDER if NAMES[r] in people]
            supplied = witness.get("routes", [])
            if not expected and cast_via.endswith("_partial"):
                routes = []
            elif set(supplied) != set(expected or ["other"]):
                conflicts.append("鉴赏人物标签与画中人名不一致")
            else:
                routes = expected or ["other"]
        if not routes:
            blockers.append("出镜人未核实")
    if use in ("cutin", "background", "other") and not direct and c_ok and cast["routes"] and cast["people"]:
        # A cut-in may contain a face, and an ordinary setting may have passers-by.
        # They remain searchable by name without becoming personal CGs.
        if use == "background" and cast["primary"]:
            conflicts.append("地点背景与具名主角判定冲突")
    unidentified = count - len(people) if count is not None else None
    explicitly_counted = (direct and visual.get("preview_ok") is True and unidentified
                          and visual.get("unidentified_count") == unidentified)
    if unidentified and not explicitly_counted:
        blockers.append("尚有未确认出镜人")
    if count is not None and count < 0:
        raise ValueError((key, "negative person count"))
    reasons = [kind["reason"]]
    if use == "cg" or people or cast["review"]:
        reasons.append(cast["reason"])
    if visual:
        reasons.append(visual["reason"])
        if visual.get("review_reason"):
            reasons.append(visual["review_reason"])
    evidence_lines = {n: lookup[key] for n, lookup in lines.items() if key in lookup}
    evidence = list(dict.fromkeys(
        text for row in (kind, cast, visual) if row for text in row["evidence"]
    ))
    preview_denied = proof_status(key, link, visual, gallery, tables["links"])
    result = {
        **source,
        "label": link["label"], "id": old["id"] if old else "",
        "gallery_group": group(old) if old else "",
        "gallery_gate": link.get("gallery_gate", "") if old else "",
        "selected_source": link.get("selected_source") or "",
        "selected_source_key": link.get("selected_source_key") or "",
        "selected_gate": link.get("selected_gate", ""), "selected_gallery_keys": link.get("selected_gallery_keys", []),
        "age_gate": link["age_gate"], "rating_hits": link.get("rating_hits", []),
        "rating_scene_hits": link.get("rating_scene_hits", []), "review_labels": link.get("review_labels", {}),
        "visual_age_gate": visual.get("age_gate", "") if visual else "",
        "age_evidence": visual.get("age_evidence", {}) if visual else {},
        "preview_ok": not preview_denied,
        "preview_reason": preview_denied or ("原图与分级恢复后的两处普通地点调用逐键核准"
                                            if visual["age_evidence"].get("exception") == PLACEMENT
                                            else "原图、身份与全年龄场次逐键核准"),
        "trial_excluded": bool(visual and visual.get("trial_excluded") is True),
        "kind": use, "subtype": kind.get("subtype", "") if use == kind["kind"] else "",
        "kind_via": kind_via, "cast_via": cast_via,
        "kind_confidence": "high" if kind_via == "visual" else kind["confidence"],
        "cast_confidence": "medium" if cast_via.endswith("_partial") else ("high" if witness else cast["confidence"]),
        "proposed_kind": kind.get("candidate_kind", kind["kind"]), "proposed_routes": cast["routes"],
        "routes": routes, "people": people, "primary": primary,
        "personal_routes": personal, "personal_basis": basis,
        "personal_pending": basis in ("unconfirmed", "conflicting"),
        "companions": [p for p in people if p not in primary],
        "person_count": count, "unidentified_count": unidentified, "multi": max(len(people), count or 0) > 1,
        "person_count_is_lower_bound": lower_bound,
        "story_routes": cast.get("story_routes", []), "candidates": cast.get("candidates", []),
        "candidate_evidence": cast.get("candidate_evidence", []),
        "native_gallery": cast.get("native_gallery", []), "recall_routes": cast.get("recall_routes", []),
        "personal_gallery": cast.get("personal_gallery", []), "gallery_candidates": cast.get("gallery_candidates", []),
        "personal_gallery_selected": cast.get("personal_gallery_selected", []),
        "archival_gallery": cast.get("archival_gallery", []),
        "reviewed_gallery": cast.get("reviewed_gallery", []),
        "gallery_evidence": cast.get("gallery_evidence", []),
        "cast_basis": cast.get("basis", ""), "cast_flags": cast.get("flags", []), "kind_rule": kind.get("rule", ""),
        "kind_flags": kind.get("flags", []),
        "pov": cast.get("pov", []), "narrative": cast.get("narrative", []),
        "sources": old["sources"] if old else link["sources"], "source_keys": link["source_keys"],
        "related_keys": link["related_keys"], "job_ids": link.get("job_ids", []),
        "visits": old["visits"] if old else link["visits"], "gates": old["gates"] if old else link.get("gates", []),
        "reason": " · ".join(dict.fromkeys(reasons)), "evidence": evidence, "evidence_rows": evidence_lines,
        "conflicts": conflicts, "pending": blockers,
        "kind_changed": use != "uncertain" and use != old_kind,
        "routes_changed": False, "routes_added": bool(not old and personal),
    }
    return result


def reconcile(entries):
    """Preserve per-role data and quarantine true contradictions across exact byte aliases."""
    grouped = defaultdict(list)
    for row in entries:
        grouped[row["sha256"]].append(row)
    for digest, records in grouped.items():
        first = records[0]
        check(all((e["bytes"], e["width"], e["height"]) ==
                  (first["bytes"], first["width"], first["height"]) for e in records),
              ("identical bytes, different physical metadata", digest))
        if len(records) == 1:
            continue
        restricted = any(r["age_gate"] == "restricted" or r["gallery_gate"] == "restricted" for r in records)
        # Different uses can be legitimate. Keep each alias separate and require review before preview.
        kinds = {r["kind"] for r in records} - {"uncertain"}
        disagreement = people_conflict([r for r in records if r["cast_via"] and r["kind"] == "cg"])
        for r in records:
            if restricted and r["age_gate"] != "restricted":
                r["conflicts"].append("相同文件另有受限来源")
            if len(kinds) > 1:
                r["conflicts"].append("相同文件的用途判定不一致")
            if disagreement:
                r["conflicts"].append("相同文件的出镜人判定不一致")
    return grouped


def finish(row, gallery):
    row["review"] = bool(row["conflicts"] or row["pending"])
    if row["review"] and row["preview_ok"]:
        row["preview_ok"] = False
        row["preview_reason"] = "、".join(row["conflicts"] + row["pending"])
    if row["conflicts"]:
        row["routes_changed"] = row["routes_added"] = False
        if row["kind"] == "uncertain" or "相同文件的用途判定不一致" in row["conflicts"]:
            row["kind_changed"] = False
    row["changed"] = row["kind_changed"] or row["routes_changed"]
    row["compat_changed"] = False
    row["compat_status"] = "非鉴赏来源"
    if not row["id"]:
        row["compat_kind"], row["compat_routes"] = "", []
        return
    old = gallery.by_id[row["id"]]
    kind, routes = old["kind"], old["routes"]
    use = row["kind"]
    if row["conflicts"]:
        status = "证据冲突，保留旧值"
    elif use == "uncertain":
        status = "用途待定，保留旧值"
    elif use not in SUPPORTED:
        status = "旧界面无此分类，保留旧值"
    elif row["id"] == gallery.coda_id and use != kind:
        status = "BG70 原回想依赖，保留旧值"
    elif "画面待复核" in row["pending"]:
        status = "画面待复核，保留旧值"
    elif use == "cg" and row["personal_pending"]:
        if kind == "cg":
            status = "人物待定，保留旧标签"
        else:
            kind, routes = "cg", ["other"]
            status = "已核事件，人物待定，暂列其他"
    else:
        kind, routes = use, (row["personal_routes"] or ["other"]) if use == "cg" else []
        status = "修正" if (kind, routes) != (old["kind"], old["routes"]) else "原值相符"
    check(legal_routes(routes, kind), ("compat route", row["key"]))
    row["compat_kind"], row["compat_routes"] = kind, routes
    row["compat_changed"] = (kind, routes) != (old["kind"], old["routes"])
    row["routes_changed"] = kind == old["kind"] == "cg" and routes != old["routes"]
    row["changed"] = row["kind_changed"] or row["routes_changed"]
    row["compat_status"] = status


def resolve(base, tables, lines, gallery):
    entries = [choose(k, row, tables, lines, gallery) for k, row in base.items()]
    groups = reconcile(entries)
    for row in entries:
        finish(row, gallery)
    objects, aliases = [], []
    for digest, rows in groups.items():
        first = rows[0]
        item = {k: first[k] for k in ("sha256", "bytes", "width", "height")}
        item.update(keys=[r["key"] for r in rows], canonical_path=first["path"],
                    kinds=list(dict.fromkeys(r["kind"] for r in rows)),
                    preview_keys=[r["key"] for r in rows if r["preview_ok"]],
                    has_conflicts=any(r["conflicts"] for r in rows), review=any(r["review"] for r in rows))
        objects.append(item)
        for row in rows:
            record = {f: row[f] for f in ("key", "id", "label", "path", "sha256", "gallery_group")}
            record.update(canonical_path=first["path"], canonical_key=first["key"], alias_count=len(rows))
            aliases.append(record)
    check(len(objects) == len(groups) == 3509 and len(entries) == len(aliases) == 3542, "dedup coverage")
    by_id = {r["id"]: r for r in entries if r["id"]}
    changes = {r["id"]: {"kind": r["compat_kind"], "routes": r["compat_routes"]}
               for r in by_id.values() if r["compat_changed"]}
    reference = gallery.raw | {"pictures": [old | changes.get(old["id"], {}) for old in gallery.rows]}
    display = {"schema": DISPLAY_SCHEMA, "catalog_sha256": PIN, "pictures": changes}
    gallery.validate(reference, display)
    return entries, objects, aliases, reference, display
