"""Statistics over asset rows, entities and source use rows."""
from collections import defaultdict
from itertools import combinations, groupby

from asset_data import KINDS, LINKED_STATUSES, SCHEMA_VERSION, SOURCES, USE_STATUSES


def create_name_groups(db):
    rows = db.execute("""
        SELECT kind, name_folded, source, entity_id, raw_evidence, active_decoded_evidence
        FROM asset WHERE entity_id IS NOT NULL ORDER BY kind, name_folded
    """)
    result = []
    for (kind, name), members in groupby(rows, key=lambda row: row[:2]):
        entries = list(members)
        sources = {row[2] for row in entries}
        entity_ids = {row[3] for row in entries}
        if len(entries) < 2:
            continue
        identities = defaultdict(set)
        for _kind, _name, source, entity, raw, canonical in entries:
            identities[entity, raw, canonical].add(source)
        observations, cross_source = set(), set()
        for identity_a, identity_b in combinations(identities, 2):
            observed = distinguish_identities(identity_a, identity_b)
            if observed is not None:
                observations.add(observed)
                if len(identities[identity_a] | identities[identity_b]) > 1:
                    cross_source.add(observed)
        labels = ("exact_encoding", "decoded_difference", "raw_difference", "insufficient")
        result.append((kind, name, len(entries), len(sources), len(entity_ids),
                       *(label in observations for label in labels),
                       *(label in cross_source for label in labels)))
    db.executemany("INSERT INTO name_group VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", result)


def distinguish_identities(first, second):
    a, a_raw, a_decode = first
    b, b_raw, b_decode = second
    if a == b:
        return "exact_encoding" if a_raw and b_raw and a_raw != b_raw else None
    if a_decode and b_decode:
        return "decoded_difference" if a_decode != b_decode else None
    if a_raw and b_raw:
        return "raw_difference" if a_raw != b_raw else None
    return "insufficient"


def where_filter(alias, source, kind):
    names, args = [], []
    if source is not None:
        names.append(f"{alias}.source=?")
        args.append(source)
    if kind is not None:
        names.append(f"{alias}.kind=?")
        args.append(kind)
    return " AND ".join(names) or "1", args


def summarize_assets(db, source=None, kind=None):
    predicate, args = where_filter("a", source, kind)
    catalog_count, total, have_raw, have_decoded, unknown, missing, entities, shared, shared_rows, single_source, conflicts = db.execute(f"""
        SELECT COUNT(*), COUNT(a.entity_id),
               COUNT(a.raw_evidence), COUNT(a.active_decoded_evidence),
               COUNT(CASE WHEN a.entity_id IS NOT NULL AND a.raw_evidence IS NULL
                               AND a.active_decoded_evidence IS NULL THEN 1 END),
               COUNT(CASE WHEN a.presence='missing' THEN 1 END),
               COUNT(DISTINCT a.entity_id),
               COUNT(DISTINCT CASE WHEN e.source_count>1 THEN e.entity_id END),
               COUNT(CASE WHEN e.source_count>1 THEN 1 END),
               COUNT(DISTINCT CASE WHEN e.source_count=1 THEN e.entity_id END),
               COUNT(DISTINCT CASE WHEN e.has_raw_conflict=1 THEN e.entity_id END)
        FROM asset a LEFT JOIN entity e USING(entity_id)
        WHERE {predicate}
    """, args).fetchone()
    alias_groups, alias_extra_rows = db.execute(f"""
        SELECT COUNT(*), COALESCE(SUM(rows_in_source - 1), 0) FROM (
            SELECT COUNT(*) AS rows_in_source FROM asset a
            WHERE {predicate} AND a.entity_id IS NOT NULL
            GROUP BY a.source, a.entity_id HAVING rows_in_source > 1
        )
    """, args).fetchone()
    used_rows, used_groups, shared_used_groups, shared_used_rows, unverified_rows = db.execute(f"""
        SELECT COALESCE(SUM(members),0), COUNT(*),
               COUNT(CASE WHEN sources>1 THEN 1 END),
               COALESCE(SUM(CASE WHEN sources>1 THEN members ELSE 0 END),0),
               COALESCE(SUM(unverified),0)
        FROM (
            SELECT a.entity_id, COUNT(*) AS members, COUNT(DISTINCT a.source) AS sources,
                   SUM(a.raw_evidence IS NULL AND a.active_decoded_evidence IS NULL) AS unverified
            FROM asset a WHERE {predicate} AND EXISTS (
                SELECT 1 FROM asset_use u
                WHERE u.source=a.source AND u.asset_key=a.asset_key AND u.resolved=1
            ) GROUP BY a.entity_id
        )
    """, args).fetchone()
    return {
        "catalog_rows": catalog_count,
        "asset_rows": total,
        "asset_rows_with_raw_identity": have_raw,
        "asset_rows_with_qualified_decoded_identity": have_decoded,
        "asset_rows_without_exact_identity": unknown,
        "asset_rows_explicitly_missing": missing,
        "asset_rows_with_resolved_use": used_rows,
        "entities": entities,
        "entities_with_resolved_use": used_groups,
        "used_only": {
            "source_asset_rows": used_rows,
            "content_groups": used_groups,
            "groups_used_by_multiple_selected_sources": shared_used_groups,
            "rows_in_these_groups": shared_used_rows,
            "groups_used_by_one_selected_source": used_groups - shared_used_groups,
            "rows_without_exact_identity": unverified_rows,
            "redundant_source_rows": used_rows - used_groups,
        },
        "cross_source_shared_entities": shared,
        "asset_rows_in_cross_source_shared_entities": shared_rows,
        "single_source_entities": single_source,
        "single_source_entities_with_exact_identity": single_source - unknown,
        "same_source_alias_groups": alias_groups,
        "same_source_alias_extra_rows": alias_extra_rows,
        "entities_with_conflicting_decoded_metadata_on_same_raw_bytes": conflicts,
    }


def summarize_uses(db, source=None, kind=None):
    predicate, args = where_filter("u", source, kind)
    statuses = {key: {"rows": 0, "resolved": 0, "keyed_candidates": 0} for key in USE_STATUSES}
    for key, total, resolved, keyed in db.execute(f"""
        SELECT status, COUNT(*), SUM(resolved), COUNT(asset_key)
        FROM asset_use u WHERE {predicate} GROUP BY status
    """, args):
        statuses[key] = {"rows": total, "resolved": resolved, "keyed_candidates": keyed - resolved}
    located_sites, detailed_sites, scenes = db.execute(f"""
        SELECT COALESCE(SUM(site_count), 0), COALESCE(SUM(detailed_count), 0), COUNT(*) FROM (
            SELECT COUNT(DISTINCT site_json) AS site_count, COUNT(DISTINCT site_coordinates) AS detailed_count
            FROM asset_use u WHERE {predicate} GROUP BY source, scene
        )
    """, args).fetchone()
    detailed_by_status = {key: 0 for key in USE_STATUSES}
    for status, count in db.execute(f"""
        SELECT status, COUNT(*) FROM (
            SELECT status FROM asset_use u WHERE {predicate}
            GROUP BY status, source, scene, site_coordinates
        ) GROUP BY status
    """, args):
        detailed_by_status[status] = count
    return {
        "use_rows": sum(row["rows"] for row in statuses.values()),
        "resolved_use_rows": sum(row["resolved"] for row in statuses.values()),
        "unresolved_use_rows": sum(row["rows"] - row["resolved"] for row in statuses.values()),
        "distinct_scene_sites": located_sites,
        "distinct_declared_locations": detailed_sites,
        "distinct_declared_locations_by_status": detailed_by_status,
        "direct_named_rows": statuses["direct"]["rows"],
        "conditional_and_indirect_rows": statuses["conditional"]["rows"] + statuses["indirect"]["rows"],
        "scenes_with_use_rows": scenes,
        "unresolved_link_rows": sum(statuses[k]["rows"] - statuses[k]["resolved"] for k in LINKED_STATUSES),
        "by_status": statuses,
    }


def summarize_scenes(db, source=None):
    predicate, args = where_filter("s", source, None)
    expected, used = db.execute(f"""
        SELECT COUNT(*), COUNT(CASE WHEN EXISTS(
            SELECT 1 FROM asset_use u WHERE u.source=s.source AND u.scene=s.scene
        ) THEN 1 END)
        FROM scene s WHERE {predicate}
    """, args).fetchone()
    return {"scenes": expected, "scenes_with_use_rows": used, "scenes_without_use_rows": expected - used}


def summarize_names(db, kind=None, source=None):
    predicate, args = where_filter("n", None, kind)
    if source is not None:
        predicate += """ AND EXISTS (
            SELECT 1 FROM asset a
            WHERE a.kind=n.kind AND a.name_folded=n.name_folded AND a.source=? AND a.entity_id IS NOT NULL
        )"""
        args.append(source)
    cols = ("repeat_name_groups", "repeat_name_groups_across_sources", "verified_equivalent_groups",
            "exact_encoding_variant_groups", "decoded_difference_groups",
            "raw_difference_undecided_groups", "insufficient_identity_groups",
            "cross_source_exact_encoding_variant_groups", "cross_source_decoded_difference_groups",
            "cross_source_raw_difference_undecided_groups", "cross_source_insufficient_identity_groups")
    row = db.execute(f"""
        SELECT COUNT(*),
               COUNT(CASE WHEN source_count>1 THEN 1 END),
               COUNT(CASE WHEN entity_count=1 THEN 1 END),
               COALESCE(SUM(exact_encoding_variant), 0),
               COALESCE(SUM(decoded_difference), 0),
               COALESCE(SUM(raw_difference_undecided), 0),
               COALESCE(SUM(insufficient_identity), 0),
               COALESCE(SUM(cross_source_exact_encoding_variant), 0),
               COALESCE(SUM(cross_source_decoded_difference), 0),
               COALESCE(SUM(cross_source_raw_difference_undecided), 0),
               COALESCE(SUM(cross_source_insufficient_identity), 0)
        FROM name_group n WHERE {predicate}
    """, args).fetchone()
    return dict(zip(cols, row))


def sharing_methods(db):
    return {basis: count for basis, count in db.execute("""
        SELECT basis, COUNT(*) FROM entity WHERE source_count>1 GROUP BY basis ORDER BY basis
    """)}


def make_summary(db, pins):
    return {
        "schema_version": SCHEMA_VERSION,
        "input_files": pins,
        "logical_art": {
            "confirmed_groups": db.execute("SELECT COUNT(*) FROM art_group").fetchone()[0],
            "membership_rows": db.execute("SELECT COUNT(*) FROM art_member").fetchone()[0],
            "underlying_exact_entities": db.execute("""
                SELECT COUNT(DISTINCT a.entity_id) FROM art_member m JOIN asset a USING(source, asset_key)
            """).fetchone()[0],
        },
        "totals": {
            "assets": summarize_assets(db),
            "uses": summarize_uses(db),
            "scenes": summarize_scenes(db),
            "same_names": summarize_names(db),
            "cross_source_shared_by_evidence": sharing_methods(db),
        },
        "by_source": {
            source: {
                "assets": summarize_assets(db, source),
                "uses": summarize_uses(db, source),
                "scenes": summarize_scenes(db, source),
                "same_names": summarize_names(db, source=source),
                "by_kind": {
                    kind: {"assets": summarize_assets(db, source, kind),
                           "uses": summarize_uses(db, source, kind),
                           "same_names": summarize_names(db, kind=kind, source=source)}
                    for kind in KINDS
                },
            }
            for source in SOURCES
        },
        "by_kind": {
            kind: {"assets": summarize_assets(db, kind=kind),
                   "uses": summarize_uses(db, kind=kind), "same_names": summarize_names(db, kind)}
            for kind in KINDS
        },
    }

