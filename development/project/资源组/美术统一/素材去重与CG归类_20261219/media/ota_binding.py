"""Check OTA 50_1 statically against existing source and installed bytes. No PCK extraction."""
import hashlib
import mmap
import os

from fingerprints import HERE, ROOT, R, D, F, read, require, digest, dump
from sources import FILMS, VIEWS

SHA = "300867ee1a1df4a9e2cdc307159115c0014d88a015aaf90ebe03df9bcc08e137"
PACK = "bd3931450894688f8fdb2d2ac0e537cfa96db8c0e788df930cca94e0706d6827"


def check():
    project = R.parent / "编程组/Godot正式工程"
    current = project / "重制攻坚-20261212"
    integration = project / "六源统合/project/formal"
    backend = current / "backend-20261218/project/formal"
    pack = F / "Wingless.pck"
    require(digest(pack) == PACK, "a new release needs a new code comparison")
    probes = [
        (integration / "media_address.gd", None),
        (integration / "side_host.gd", None),
        (current / "runtime/project/formal/side_ota.gd", None),
        (backend / "presentation_catalog.gd", None),
        (backend / "presentation.gd", (1098, 1099)),
        (backend / "presentation.gd", (1581, 1587)),
    ]
    checks = []
    with pack.open("rb") as fh, mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ) as view:
        for path, lines in probes:
            pattern = path.read_bytes()
            if lines:
                pattern = b"".join(pattern.splitlines(True)[lines[0]-1:lines[1]])
            offset = view.find(pattern)
            require(offset >= 0 and view.find(pattern, offset+1) < 0, (path, lines))
            checks.append({"source": path.as_posix(), "lines": list(lines) if lines else "entire_file",
                           "matched_bytes": len(pattern), "offset": offset,
                           "pattern_sha256": hashlib.sha256(pattern).hexdigest()})
    index = read(VIEWS[1])
    scene, = [x for x in index["scenes"] if x["source"] == "OTA" and x["scene"] == "50_1"]
    records = read(D / scene["file"])
    pos, = [i for i, x in enumerate(records) if x.get("kind") == "video"
            and x.get("reference", {}).get("use_id") == 82041]
    record = records[pos]
    contract = read(FILMS)["entries"]["ota.op"]
    ref = record["reference"]
    require(contract["trigger"] == {"source": "OTA", "scene": "50_1", "coordinate": "TOB_FILE",
                                    "site": 31482}, "wrong trigger")
    for k, v in {"source": "OTA", "scene": "50_1", "asset_key": "ota:data.lpk:op.mpg",
                 "use_id": 82041}.items():
        require(ref[k] == contract["media"][k] == v, k)
    uri = record["files"]["main"]
    require(uri == f"res://media/r05/objects/30/{SHA}.mp4" and not (D / uri[6:]).exists()
            and record["r05_canonical_id"] == "file-sha256-" + SHA, uri)
    movies = read(D / "presentation-movies.json")["movies"]
    mpos, = [i for i, x in enumerate(movies) if x["source"] == "OTA" and x["asset_key"] == ref["asset_key"]]
    movie = movies[mpos]
    require(not {"scene", "step_id", "use_id"}.intersection(movie), "check movie gates")
    target = movie["resource_path"]
    require(movie["sha256"] == SHA and target == f"res://media/30/{SHA}.mp4"
            and (D / target[6:]).is_file(), "film binding missing")
    return {"pack_sha256": PACK, "code_comparisons": checks, "scene_manifest": scene["file"],
            "scene_record": pos, "requested_uri": uri, "requested_has_physical_file": False,
            "r05_local_alternate": False, "movie_record": mpos, "trigger_id": "ota.op",
            "binding_uri": target, "sha256": SHA, "runtime_playback_tested": False}


if __name__ == "__main__":
    os.chdir(ROOT)
    print(dump(check()))
