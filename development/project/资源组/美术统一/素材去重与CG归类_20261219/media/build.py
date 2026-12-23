"""Construct a new immutable inventory from a completed byte scan. No media writes."""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path

from fingerprints import (HERE, ROOT, S, F, STAGE, WORK, EXTS, dump, files,
                          require, stamp, digest, read)
from sources import Index
from conditions import check_code
from ota_binding import check as ota_check


def rows(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def save(path, contents):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        for row in contents:
            stream.write(dump(row) + "\n")


def inventory():
    by_sha = defaultdict(list)
    expected = {p.as_posix(): (size, labels) for p, size, labels in files()}
    for row in rows(STAGE):
        path, keys, pid, n, mtime, links, sha, allocated = row
        size, labels = expected.pop(path)
        p = Path(path)
        st = p.stat()
        require(stamp(st) == (pid, n, mtime) and st.st_nlink == links and keys == labels
                and n == (size or n) and p.stem == sha, f"inventory drift at {path}")
        by_sha[sha].append({"key": "m:" + path, "path": path, "sha256": sha, "bytes": n,
                            "physical_id": pid, "allocated_bytes": allocated, "links": links,
                            "mtime_ns": mtime, "role": EXTS[p.suffix.lower()], "keys": keys})
    require(not expected, f"{len(expected)} paths missing from scan")
    return by_sha


def aggregate(by_sha):
    stats = Counter()
    for field in ("path_count", "physical_count", "object_count", "duplicate_groups",
                  "logical_bytes", "physical_bytes", "unique_bytes", "allocated_bytes",
                  "canonical_allocated_bytes", "shared_outside_count",
                  "reclaimed_bytes", "copied_media_bytes"):
        stats[field] = 0
    objects = []
    physical_sha = {}
    roles = defaultdict(Counter)
    for sha, rows_for_sha in sorted(by_sha.items()):
        # Prefer the permanent library as a reference only. Never rewrite a player package.
        rows_for_sha.sort(key=lambda a: ("release" in a["keys"], a["path"]))
        head = rows_for_sha[0]
        n = head["bytes"]
        pids = Counter(a["physical_id"] for a in rows_for_sha)
        distinct = {}
        for a in rows_for_sha:
            pid = a["physical_id"]
            require(physical_sha.setdefault(pid, sha) == sha, f"ambiguous identity {pid}")
            require(a["bytes"] == n and pids[pid] <= a["links"] and
                    distinct.setdefault(pid, (a["allocated_bytes"], a["links"])) ==
                    (a["allocated_bytes"], a["links"]), a["path"])
            scope = "release" if "release" in a["keys"] else "library"
            roles[scope][Path(a["path"]).suffix] += 1
            roles[scope]["paths"] += 1
            roles[scope]["bytes"] += n
        stats["path_count"] += len(rows_for_sha)
        stats["physical_count"] += len(pids)
        stats["object_count"] += 1
        stats["duplicate_groups"] += int(len(rows_for_sha) > 1)
        stats["logical_bytes"] += n * len(rows_for_sha)
        stats["physical_bytes"] += n * len(pids)
        stats["unique_bytes"] += n
        stats["allocated_bytes"] += sum(v[0] for v in distinct.values())
        stats["canonical_allocated_bytes"] += head["allocated_bytes"]
        stats["shared_outside_count"] += sum(nlinks > pids[k] for k, (_, nlinks) in distinct.items())
        objects.append({"sha256": sha, "bytes": n, "canonical_path": head["path"],
                        "path_count": len(rows_for_sha), "physical_count": len(pids),
                        "roles": sorted({a["role"] for a in rows_for_sha})})
    stats["logical_duplicate_bytes"] = stats["logical_bytes"] - stats["unique_bytes"]
    stats["hardlink_overlap_bytes"] = stats["logical_bytes"] - stats["physical_bytes"]
    stats["theoretical_duplicate_bytes"] = stats["physical_bytes"] - stats["unique_bytes"]
    stats["theoretical_allocated_difference"] = stats["allocated_bytes"] - stats["canonical_allocated_bytes"]
    return objects, {**stats, "scope": dict(roles)}


def build(out, from_r01=False):
    for name in ("objects.jsonl", "aliases.jsonl", "references.jsonl", "redirects.jsonl",
                 "unbound.jsonl", "inputs.json", "summary.json", "ota-movie.json",
                 "candidates.jsonl", "policy-contexts.jsonl", "code-checks.json"):
        require(not (out / name).exists(), f"refuse overwrite: {name}")
    if from_r01:
        source = WORK / "retained-r01"
        require(digest(source / "freeze.json") ==
                "57d422e6a5ad1b0a97c2db32df6e544b4bdeb6f70d98460b637d5d9146fb7702", "wrong r01")
        for name, pin in read(source / "freeze.json")["sha256"].items():
            require(digest(source / name) == pin, name)
        by_sha = defaultdict(list)
        for a in rows(source / "aliases.jsonl"):
            by_sha[a["sha256"]].append(a)
    else:
        by_sha = inventory()
    objects, summary = aggregate(by_sha)
    refs = Index(by_sha).collect()
    movie = ota_check()
    require("res://" + Path(next(a["path"] for a in by_sha[movie["sha256"]]
                                 if "release" in a["keys"])).relative_to(F / "formal_data").as_posix()
            == movie["binding_uri"], "OTA movie hash check failed")
    summary.update({"schema": "WINGS-ART-01/media/r02",
                    "roots": {"library": S.as_posix(), "release": F.as_posix()},
                    "bindings": dict(sorted(refs.stats.items())),
                    "candidates": {"pointers": len(refs.candidates), "uris": len({r["uri"] for r in refs.candidates})},
                    "policy_contexts": dict(Counter(
                        ("identity_match" if row["identity_match"] else "identity_mismatch")
                        for row in refs.contexts)),
                    "exceptions": dict(Counter(x["kind"] for x in refs.missing))})
    out.mkdir(exist_ok=True, parents=True)
    if not from_r01:
        save(out / "objects.jsonl", objects)
        save(out / "aliases.jsonl", (a for sha in sorted(by_sha) for a in by_sha[sha]))
    save(out / "references.jsonl", ({"sha256": sha, **refs.records.get(sha, {})}
                                    for sha in sorted(by_sha)))
    save(out / "redirects.jsonl", refs.redirects)
    save(out / "candidates.jsonl", refs.candidates)
    save(out / "policy-contexts.jsonl", refs.contexts)
    save(out / "code-checks.json", [check_code()])
    if from_r01:
        require(list(refs.docs.values()) == read(source / "inputs.json") and
                movie == read(source / "ota-movie.json") and
                refs.missing == list(rows(source / "unbound.jsonl")) and
                objects == list(rows(source / "objects.jsonl")), "unexpected input delta")
    else:
        save(out / "unbound.jsonl", refs.missing)
        save(out / "inputs.json", [list(refs.docs.values())])
        save(out / "ota-movie.json", [movie])
    with (out / "summary.json").open("x", encoding="utf-8", newline="\n") as fp:
        json.dump(summary, fp, ensure_ascii=False, indent=2)
        fp.write("\n")
    print(dump(summary))


if __name__ == "__main__":
    os.chdir(ROOT)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Initial owner build into an empty media folder")
    parser.add_argument("--from-r01", action="store_true", help="Build only updated r02 metadata using the r01 freeze")
    args = parser.parse_args()
    require(not (args.publish and args.from_r01), "delta output must be isolated")
    build(HERE if args.publish else WORK / ("delta-r02" if args.from_r01 else "rebuild"), args.from_r01)
