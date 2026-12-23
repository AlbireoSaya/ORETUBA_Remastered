"""Synthetic regression tests for import, identity, and normal CLI queries."""
from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import gzip
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from asset_data import DATABASE, SOURCES, SUMMARY, DataError, build


def fp(value):
    return sha256(value.encode()).hexdigest()


def asset(key, kind, name, raw, **metadata):
    return {"key": key, "kind": kind, "name": name, "raw_sha256": fp(raw) if raw else None,
            "locator": {"path": "fixture.ARC", "member": key}, **metadata}


def raster(key, raw, pixels, **metadata):
    fields = {"visual_sha256": fp(pixels), "visual_format": "rgba8",
              "frame_count": 1, "width": 2, "height": 1}
    return asset(key, "image", "PIC\\scene.PNG", raw, **{**fields, **metadata})


def audio(key, raw, **metadata):
    fields = {"pcm_sha256": fp("complete-audio"), "pcm_format": "s32le",
              "sample_rate": 48000, "channels": 2, "samples": 100, "channel_layout": "stereo"}
    return asset(key, "audio", "music.ogg", raw, **{**fields, **metadata})


def write_rows(path, rows):
    with gzip.open(path, "wt", encoding="utf-8") as output:
        for row in rows:
            output.write(json.dumps(row, ensure_ascii=False) + "\n")


def fixture(root):
    records = {
        "OT": [
            raster("original", "A", "pixels", bindings=["background"]),
            raster("alias", "A", "pixels", bindings=["overlay"], pivot=[3, 4]),
            audio("sound", "S1", loop=[2, 88]),
            raster("contradict-a", "B", "mixed-a"),
            asset("unknown", "other", "unknown.dat", None, status="missing_original_member"),
            asset("latent-first", "image", "clips", "L1", visual_sha256=fp("frame-zero"),
                  visual_format="rgba8", frame_count=1, width=3, height=2),
        ],
        "OTA": [
            asset("other-encode", "image", "pic/scene.png", "C", visual_sha256=fp("pixels"), width=2, height=1),
            audio("sound", "S2", channel_layout=["FL", "FR"]),
            raster("outside", "D", "mixed-a"),
            raster("contradict-b", "B", "mixed-b"),
            asset("latent-other", "image", "clips", "L2", visual_sha256=fp("frame-zero"), width=3, height=2),
        ],
        "OTV": [
            raster("animated", "E", "pixels", frame_count=2, animated=True),
            asset("video", "video", "movie.mpg", "A"),
            audio("order-unknown", "S3", channel_layout="2 channels"),
            audio("reverse-order", "S4", channel_layout=["FR", "FL"]),
            asset("latent-animation", "image", "clips", "L1", animated=True, frame_count=2),
        ],
        "OTR": [
            asset("first-child", "image", "first.png", "P", locator=[{"path": "parent.arc", "frame": 0}]),
            asset("second-child", "image", "second.png", "P", raw_scope="subresource", container_sha256=fp("P")),
            audio("length-unknown", "S5", decode_status="pcm_length_differs_from_header"),
            raster("unqualified", "F", "pixels", visual_scope="first_frame"),
        ],
        "NP": [
            raster("confirmed-different", "G", "different"),
            raster("different-size", "H", "pixels", width=1),
            audio("shorter", "S6", samples=99),
            audio("undecoded-but-byte-identical", "S1", pcm_sha256=None),
        ],
    }
    for source in SOURCES:
        directory = root / source
        directory.mkdir(parents=True)
        write_rows(directory / "assets.jsonl.gz", records[source])
        write_rows(directory / "scenes.jsonl.gz", [{"scene": "s01_01a.sob"}, {"scene": 10}])
        write_rows(directory / "uses.jsonl.gz", [])
    manifest = root / "OTA" / "manifest.json"
    manifest.write_text('{"fingerprint_contracts":{"visual_format":"rgba8","frame_count":1}}', encoding="utf-8")
    uses = [
        {"scene": "s01_01a.sob", "site": 8, "kind": "image", "name": "PIC/scene.PNG", "key": "original",
         "status": "direct", "role": "background"},
        {"scene": "s01_01a.sob", "site": 8, "kind": "image", "name": "alt overlay", "key": "alias",
         "status": "conditional", "condition": {"flag": 9}},
        {"scene": "s01_01a.sob", "site": {"opcode": 406, "index": 1}, "kind": "audio", "name": "music.ogg",
         "key": "sound", "status": "indirect", "via": ["config", "music table"]},
        {"scene": "s01_01a.sob", "site": 20, "kind": "image", "name": "dynamic name",
         "key": None, "status": "dynamic"},
        {"scene": "s01_01a.sob", "site": 21, "kind": "image", "name": "missing.png",
         "key": "alias", "status": "missing"},
        {"scene": "s01_01a.sob", "site": 22, "kind": "image", "name": "uncertain",
         "key": None, "status": "direct"},
        {"scene": "s01_01a.sob", "site": 23, "kind": "other", "name": "unknown.dat",
         "key": "unknown", "status": "indirect"},
        {"scene": "s01_01a.sob", "site": 23, "line": 104, "script_owner": "local", "kind": "audio",
         "name": "ASU30001", "key": None, "status": "missing"},
    ]
    write_rows(root / "OT" / "uses.jsonl.gz", uses)
    return uses


def check_database(path, summary):
    with closing(sqlite3.connect(path / DATABASE)) as db:
        groups = dict(db.execute("SELECT source||'/'||asset_key, entity_id FROM asset"))
        assert groups["OT/original"] == groups["OT/alias"] == groups["OTA/other-encode"]
        assert len({groups[key] for key in (
            "OT/original", "OTV/animated", "OTV/video", "OTR/unqualified",
            "NP/confirmed-different", "NP/different-size",
        )}) == 6
        assert groups["OT/sound"] == groups["OTA/sound"] == groups["NP/undecoded-but-byte-identical"]
        assert len({groups[key] for key in (
            "OT/sound", "OTV/order-unknown", "OTV/reverse-order", "OTR/length-unknown", "NP/shorter",
        )}) == 5
        assert groups["OT/contradict-a"] == groups["OTA/contradict-b"] != groups["OTA/outside"]
        assert groups["OTR/first-child"] != groups["OTR/second-child"]
        assert groups["OT/latent-first"] == groups["OTV/latent-animation"] != groups["OTA/latent-other"]
        assert dict(db.execute("SELECT asset_key, raw_reason FROM asset WHERE source='OTR'")) == {
            "first-child": "parent_or_unspecified_child_scope", "second-child": "raw_digest_is_parent_digest",
            "length-unknown": "qualified", "unqualified": "qualified",
        }
        assert [*db.execute("PRAGMA foreign_key_check")] == []
        row = db.execute("""
            SELECT exact_encoding_variant, decoded_difference, raw_difference_undecided, insufficient_identity
            FROM name_group WHERE kind='image' AND name_folded='pic/scene.png'
        """).fetchone()
        assert row == (1, 1, 1, 0)
    assert summary["totals"]["assets"]["catalog_rows"] == 24
    assert summary["totals"]["assets"]["asset_rows"] == 23
    assert summary["totals"]["assets"]["cross_source_shared_entities"] == 4
    assert summary["totals"]["assets"]["asset_rows_in_cross_source_shared_entities"] == 10
    assert summary["totals"]["assets"]["same_source_alias_extra_rows"] == 1
    assert summary["totals"]["assets"]["asset_rows_without_exact_identity"] == 2
    assert summary["totals"]["uses"]["use_rows"] == 8
    assert summary["totals"]["uses"]["distinct_scene_sites"] == 6
    assert summary["totals"]["uses"]["distinct_declared_locations"] == 7
    assert summary["totals"]["assets"]["asset_rows_explicitly_missing"] == 1
    assert summary["totals"]["uses"]["resolved_use_rows"] == 3
    assert summary["totals"]["uses"]["unresolved_link_rows"] == 2
    assert summary["totals"]["uses"]["by_status"]["missing"]["keyed_candidates"] == 1
    assert summary["totals"]["scenes"]["scenes_without_use_rows"] == 9


def cli(database, *args):
    result = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(Path(__file__).with_name("asset_index.py")),
         *args, "--db", str(database), "--json"], check=True, stdout=subprocess.PIPE,
    )
    return json.loads(result.stdout)


def check_queries(database):
    scene = cli(database, "scene", "ot", "S01_01A", "--kind", "image", "--limit", "0")
    assert scene["matched"] == 5
    assert scene["uses"][1]["original"]["condition"] == {"flag": 9}
    assert scene["uses"][0]["locator"] == {"path": "fixture.ARC", "member": "original"}
    assert cli(database, "scene", "NP", "10")["matched"] == 0
    assert cli(database, "scenes", "OTA", "--contains", "01a")["matched"] == 1
    sound = cli(database, "asset", "OT", "sound")
    assert sound["uses"][0]["original"]["via"] == ["config", "music table"]
    assert sound["asset"]["original"]["loop"] == [2, 88]
    shared = cli(database, "entity", sound["asset"]["entity"][:12])
    assert shared["representative"]["source"] == "OT"
    assert {m["source"] for m in shared["assets"]} == {"OT", "OTA", "NP"}
    assert cli(database, "name", "PIC/SCENE.PNG")["matched"] == 10
    by_original_request = cli(database, "name", "asu30001", "--status", "missing", "--source", "OT")
    assert by_original_request["matched"] == 0 and by_original_request["matched_use_rows"] == 1
    assert by_original_request["uses"][0]["key"] is None and by_original_request["uses"][0]["site"] == 23
    absent = cli(database, "name", "unknown.dat")["uses"][0]
    assert absent["key"] == "unknown" and not absent["resolved"] and absent["asset_presence"] == "missing"
    assert absent["entity"] is None
    assert cli(database, "name", "PIC/SCENE.PNG", "--source", "NP")["matched"] == 2
    assert not cli(database, "name", "PIC/SCENE.PNG", "--source", "OTR", "--kind", "audio")["groups"]
    claim = cli(database, "art", "same original image")
    assert {asset["source"] for asset in claim["assets"]} == {"OT", "NP"}
    assert len({asset["entity"] for asset in claim["assets"]}) == 2
    assert claim["canonical"]["locator"]["member"] == "original"
    assert next(row for row in claim["assets"] if row["source"] == "NP")["version_mapping"]["transform"] == [1, 2]
    assert cli(database, "asset", "OT", "original")["logical_art_groups"] == ["same original image"]
    assert cli(database, "stats", "--source", "NP", "--kind", "audio")["statistics"]["assets"]["asset_rows"] == 2


def reject(root, target, use, reason):
    write_rows(root / "OT" / "uses.jsonl.gz", [use])
    try:
        build(root, target)
    except DataError as error:
        assert reason in str(error), error
        assert "uses.jsonl.gz:1:" in str(error), error
    else:
        raise AssertionError("invalid source unexpectedly published")
    assert not target.exists()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=Path.cwd())
    args = parser.parse_args()
    with TemporaryDirectory(prefix="asset-index-test-", dir=args.work) as temporary:
        working = Path(temporary)
        root, target = working / "delivery", working / "published"
        use = fixture(root)
        claim_path = working / "reviewed-original-art.jsonl"
        claim_path.write_text(json.dumps({
            "group": "same original image", "evidence": "synthetic visual review",
            "canonical": {"source": "OT", "key": "original"},
            "members": [{"source": "OT", "key": "original"},
                        {"source": "NP", "key": "confirmed-different", "transform": [1, 2]}],
        }) + "\n", encoding="utf-8")
        summary = build(root, target, claim_path)
        assert summary["logical_art"]["confirmed_groups"] == 1
        assert summary["logical_art"]["underlying_exact_entities"] == 2
        assert json.loads((target / SUMMARY).read_bytes()) == summary
        check_database(target, summary)
        check_queries(target / DATABASE)
        reject(root, working / "unknown-key", {**use[0], "key": "absent"}, "unknown asset key")
        reject(root, working / "unknown-scene", {**use[0], "scene": "absent"}, "unknown scene")
        reject(root, working / "wrong-kind", {**use[0], "kind": "audio"}, "use says")
        assert sorted(path.name for path in target.iterdir()) == [DATABASE, SUMMARY]
    print("Five-source fixture passed: exact identity, evidence limits, usage and CLI queries.")


if __name__ == "__main__":
    main()

