"""Resolve exact source-archive identity for different installed image variants."""
from collections import Counter, defaultdict
from contextlib import closing
import json

from compare_release import (OUT, R05, image_key, line, path_digest, require, rows, sqlite3, write)


def lookup_aliases(db, source_images):
    index = defaultdict(list)
    source_fields = ("visual_sha256", "width", "height")
    for source, alias, raw, native in db.execute("SELECT source, asset_key, raw_sha256, original_asset_json FROM asset_alias WHERE kind='image'"):
        evidence = json.loads(native)
        digest, width, height = (evidence.get(key) for key in source_fields)
        key = (width, height), digest
        if key in source_images and evidence.get("frame_count", 1) == 1:
            index[key].append({"source": source, "asset_key": alias, "original_archive_raw_sha256": raw,
                               "canvas": [width, height], "visual_sha256": digest,
                               "source_geometry": evidence.get("bindings"), "archive_locator": evidence.get("locator")})
    return index


def selected_original_site(db, alias, root_id):
    found = db.execute("""
          SELECT source,scene,call_id,site_json,use_id,geometry_json,canonical_id
          FROM asset_call INDEXED BY call_alias WHERE source=? AND asset_key=? AND canonical_id=?
            AND selection_status IN ('selected_original','selected_hd','selected_user_movie')
          ORDER BY scene,call_id LIMIT 3
          """, (alias["source"], alias["asset_key"], root_id)).fetchall()
    return [dict(source=s, scene=c, call_id=call, site=json.loads(site), use_id=u,
                 geometry=json.loads(g or "{}"), canonical_id=cid)
            for s, c, call, site, u, g, cid in found]


def main():
    input_rows = list(rows(OUT / "安装独有实体与现用路径.jsonl"))
    require(len(input_rows) == 3122, "missing installed-only inventory")
    relevant = {}
    with closing(sqlite3.connect((R05 / "catalog.sqlite3").as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        for row in input_rows:
            if row["decoded_image"]:
                relevant[row["sha256"]] = image_key(row["decoded_image"])
        origin_by_image = lookup_aliases(db, set(relevant.values()))
        canonical_for_exact_pixels = {}
        for obj, f in db.execute("SELECT object_id,relative_path FROM media_object WHERE image_json IS NOT NULL"):
            canonical_for_exact_pixels[obj] = f

        counts = Counter()
        with (OUT / "旧图版本与原档像素依据.jsonl").open("w", encoding="utf-8", newline="\n") as out:
            for row in input_rows:
                key = relevant.get(row["sha256"])
                hits = origin_by_image.get(key, ())
                if not hits:
                    continue
                (width, height), pix = key
                default_object_id = f"image-rgba8-{width}x{height}-{pix}"
                selected = [site for alias in hits for site in selected_original_site(db, alias, default_object_id)]
                if selected:
                    disposition = "other_admitted_sites_use_the_same_native_image"
                elif default_object_id in canonical_for_exact_pixels:
                    disposition = "same_r05_image_object_independent_of_site"
                else:
                    disposition = "authentic_archive_version_without_selected_r05_entity"
                counts[disposition] += 1
                line(out, {"installed_path": row["installed_path"], "installed_sha256": row["sha256"],
                           "disposition": disposition, "original_archive_aliases": hits,
                           "admitted_same_image_sample": selected[:12],
                           "same_rgba_r05_path": canonical_for_exact_pixels.get(default_object_id),
                           "registration_count": len(row["registrations_in_audit"])})
        same_original = Counter()
        with (OUT / "原调用当前选定版本与原档.jsonl").open("w", encoding="utf-8", newline="\n") as out:
            for name in ("原位图声差量.jsonl", "首章专用入口差量.jsonl"):
                for row in rows(OUT / name):
                    target = row.get("target")
                    if not target or target["kind"] != "image":
                        continue
                    exact = []
                    for part, uri in row["installed_files"].items():
                        digest = path_digest(uri)
                        if digest in relevant:
                            hits = origin_by_image.get(relevant[digest], ())
                            for alias in hits:
                                if (target["source"], target["asset_key"]) == (alias["source"], alias["asset_key"]):
                                    exact.append({"part": part, "installed_path": uri, **alias})
                    if exact:
                        disposition = "selected_hd_uses_original_native_geometry" if target["selection_status"] == "selected_hd" else "exact_original_pixels_in_old_use"
                        same_original[row["entry"], disposition] += 1
                        line(out, {"entry": row["entry"], "location": row["location"], "target": target,
                                   "original_pixel_parts": exact, "disposition": disposition,
                                   "geometry_deltas": row["geometry_deltas"]})

    write(OUT / "原档像素版本回执.json", {"schema": "wingless-build16-r05-archive-image-variants/1",
          "installed_only_images_examined": len(relevant), "source_archive_exact_rgba_images_by_disposition": counts,
          "exact_call_old_matches_original_archive_by_disposition": {"/".join(k): n for k, n in sorted(same_original.items())},
          "evidence_scope": "Compare complete still-image RGBA plus width/height against indexed original archive only. "
                            "Original coordinates and current release admission are checked independently. No visual similarity."})


if __name__ == "__main__":
    main()

