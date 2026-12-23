"""Verify the NP retail voice set and project the verified result by original use ID."""

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
NP = HERE.parent
ROOT = next(parent for parent in HERE.parents if (parent / "Galgame.md").is_file())
ORIGINAL = ROOT / "工程/涅布＊普拉斯/游戏本体"
BACKUP = ROOT / "备份/涅布＊普拉斯"
LOCAL = Path("X:/E盘暂存/codex借用")
DISC = LOCAL / "其他gal/NP/NavelPLUS.iso"
UPDATE = DISC.parent / "NavelPLUS_V101"
SEM = LOCAL / "临时/unified-semantics-20261114"
LOOKUP = SEM / "np-20261121-start/voice-archive-availability-r01/receipt.json"
LOOKUP_REVIEW = SEM / "np-20261121-review/voice-archive-availability-r01/review.md"
SOURCE_DB = ROOT / "工具/五源素材索引/asset-index.sqlite3"
sys.path.insert(0, str(ROOT / ".zcode/skills/bgi-unpack"))
from bgi_arc import ArcFile
from bw_decode import parse_bw

VOICE_ARCHIVES = ("data04100.arc", "data04300.arc", "data04600.arc")
COPIES = {
    "zh_release": ROOT / "成品/涅布＊普拉斯",
    "historical_private_run": LOCAL / "子代理工作区/ISSUE-20261011-02/v3-20261111/runtime-delivery/thread1121/np-private-run/game",
}
LOCKED = {
    "base_index": "de621c7d4096bb0a011685563c1fa64f4c99d58e800574a8328ccec8e882619f",
    "archive_lookup": "8f937370a502e0c7a24ffe3223fc9287f4da8dd9faca1cc1b845d585472e78ce",
    "source_index": "5534f9f2dee2c6c6edf7a3285f5942d179163eb9edd9086febb127bebd4e593c",
}


def compact(row):
    return json.dumps(row, ensure_ascii=False, separators=(",", ":"))


def write_artifact(name, value, write):
    path = HERE / name
    data = value.encode("utf-8")
    if write:
        with path.open("xb") as stream:
            stream.write(data)
    else:
        assert path.read_bytes() == data, path
    return hashlib.sha256(data).hexdigest()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def names_in_index(index, count, archive_bytes):
    assert len(index) == count * 0x20
    names = []
    for i in range(count):
        tag, offset, size = struct.unpack_from("<16sII", index, i * 0x20)
        assert 0x10 + len(index) + offset + size <= archive_bytes
        names.append(tag.split(b"\0", 1)[0].decode("cp932"))
    return names


@dataclass(frozen=True)
class DiscArchive:
    name: str
    size: int
    checksum: str
    members: tuple


def disc_listing(sevenzip):
    result = subprocess.check_output([sevenzip, "l", "-slt", "-sccUTF-8", str(DISC)], text=True, encoding="utf-8")
    tail = result.split("----------", 1)[1]
    files = {}
    for block in re.split(r"\n\s*\n", tail):
        fields = dict(line.split(" = ", 1) for line in block.splitlines() if " = " in line)
        if fields.get("Size"):
            files[fields["Path"].replace("\\", "/")] = int(fields["Size"])
    return files


def disc_archive(sevenzip, member, length):
    with subprocess.Popen(
        [sevenzip, "x", "-so", "-spd", "-bd", str(DISC), member.replace("/", "\\")],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    ) as child:
        stream = child.stdout
        head = stream.read(0x10)
        assert head[:0x0C] == b"PackFile    ", (member, head)
        count = struct.unpack_from("<I", head, 0x0C)[0]
        index = stream.read(count * 0x20)
        names = names_in_index(index, count, length)
        checksum = hashlib.sha256(head + index)
        total = len(head + index)
        while chunk := stream.read(2**22):
            checksum.update(chunk)
            total += len(chunk)
        assert child.wait() == 0 and total == length, (member, total, length)
    return DiscArchive(member.split("/")[-1], total, checksum.hexdigest(), tuple(names))


def disc_file(sevenzip, member):
    return subprocess.check_output([sevenzip, "x", "-so", "-spd", "-bd", str(DISC), member.replace("/", "\\")])


def normalized(name):
    name = name.casefold()
    return re.sub(r"\.(ogg|wav|bw|at3|aac)$", "", name).removeprefix("np_")


def hvl_voice_entries(data):
    count = struct.unpack_from("<I", data, 12)[0]
    assert data[:8] == b"BHV_____" and len(data) == 16 + count * 64
    names = [data[i:i + 56].split(b"\0", 1)[0].decode("cp932") for i in range(16, len(data), 64)]
    return sorted(name for name in names if re.fullmatch(r"data04\d\d\d\.arc", name))


def archive_inputs(sevenzip):
    files = disc_listing(sevenzip)
    archive_set = [disc_archive(sevenzip, name, size) for name, size in sorted(files.items()) if name.endswith(".arc")]
    disc_voice_names = sorted(a.name for a in archive_set if re.fullmatch(r"data04\d\d\d\.arc", a.name))
    assert disc_voice_names == list(VOICE_ARCHIVES), disc_voice_names
    assert sorted(p.name for p in UPDATE.iterdir() if p.is_file()) == ["BGI.hvl", "data01100.arc"]
    assert (ORIGINAL / "BGI.hvl").read_bytes() == (UPDATE / "BGI.hvl").read_bytes()
    assert digest(ORIGINAL / "data01100.arc") == digest(UPDATE / "data01100.arc")
    assert digest(BACKUP / "v101原件/data01100.arc") == digest(UPDATE / "data01100.arc")
    disc_hvl = disc_file(sevenzip, "NavelPLUS/BGI.hvl")
    disc_engine = disc_file(sevenzip, "NavelPLUS/NavelPlus.exe")
    assert disc_hvl == (BACKUP / "v100原件/BGI.hvl").read_bytes()
    assert disc_engine == (BACKUP / "v101原件/NavelPlus.exe").read_bytes()
    assert disc_engine == (ORIGINAL / "BGI.exe").read_bytes()
    assert disc_engine != (ORIGINAL / "NavelPlus.exe").read_bytes()
    retail_hvl_bank_names = hvl_voice_entries(disc_hvl)
    update_hvl_bank_names = hvl_voice_entries((UPDATE / "BGI.hvl").read_bytes())
    assert retail_hvl_bank_names == list(VOICE_ARCHIVES)
    assert update_hvl_bank_names == ["data04000.arc", "data04100.arc", "data04300.arc"]
    expected = {a.name: a for a in archive_set}
    assert expected["data01100.arc"].checksum == digest(BACKUP / "v100原件/data01100.arc")
    assert expected["data01100.arc"].checksum != digest(UPDATE / "data01100.arc")
    stock_arcs = sorted(ORIGINAL.glob("*.arc"))
    assert set(expected) == {p.name for p in stock_arcs}
    for stock in stock_arcs:
        if stock.name != "data01100.arc":
            assert digest(stock) == expected[stock.name].checksum, stock
    copies = {}
    for label, folder in COPIES.items():
        paths = sorted(folder.glob("data04*.arc"))
        assert [p.name for p in paths] == list(VOICE_ARCHIVES)
        copies[label] = {p.name: digest(p) for p in paths}
        assert all(fingerprint == expected[name].checksum for name, fingerprint in copies[label].items())
    return files, archive_set, copies, sha(disc_engine), sha(disc_hvl), retail_hvl_bank_names, update_hvl_bank_names


def next_print(records, i):
    # The ordinary voice wrapper sits immediately before the literal print setup.
    # Use the exact intervening setup instructions rather than a nearest-line guess.
    window = records[i + 1:i + 11]
    prefix = [0x03, 0, 0x3F, 0xFE, 0, 0, 0]
    opcodes = [instruction["original"]["opcode"] for instruction in window]
    assert opcodes in (prefix + [0, 0x03, 0x140], prefix + [0x03, 0x03, 0x140]), records[i]["site"]
    row = window[-1]
    return {"site": row["site"], "line_ref": row["original"]["line_ref"]}


def original_voice_rows(stock_voice):
    prior = read(LOOKUP)
    ordinary = {(member, code): (file, name, archive, spelling)
                for member, code, file, name, archive, spelling in prior["ordinary"]["ordinary_sites"]["a"]}
    endings = {row["member"]: row for row in prior["direct_prior_cases"]["ending_1A8"]}
    assert len(ordinary) == 641
    verified = []
    for scene_ref in rows(NP / "逐场索引.jsonl"):
        path = NP / scene_ref["machine"]
        assert digest(path) == scene_ref["sha256"], path
        scene = read(path)
        member = scene["scene"].rsplit(":", 1)[1]
        for i, row in enumerate(scene["events"]):
            resources = [u for u in row["resources"] if u["role"] in ("story_voice", "ending_voice")]
            if not resources:
                continue
            use, = resources
            code = row["site"]["CODE"]
            file = row["site"]["FILE"]
            name = use["name"]
            arc = stock_voice.get(normalized(name))
            if use["role"] == "story_voice":
                assert row["operation"] == "np.call._PlayVoice"
                assert ordinary.pop((member, code)) == (file, name, arc[0] if arc else None, arc[1] if arc else None)
                assert use["binding"]["source_args"] == [0, name, 128, -1]
            else:
                assert row["operation"] == "np.op.1A8"
                assert (member, code, name) == ("end_oretuba", endings[member]["CODE"], endings[member]["name"])
            assert use["resolved"] == bool(arc)
            assert (use["status"] == "missing") == (not arc)
            verified.append({
                "source": "NP", "scene": scene["scene"], "site": row["site"], "use_id": use["use_id"],
                "requested_name": name, "request_kind": use["role"], "original_asset_key": use["asset_key"],
                "source_args": use["binding"].get("source_args"), "physical_lane": use["binding"].get("physical_lane"),
                "original_continuation": row["next"]["lexical"],
                "following_print": next_print(scene["events"], i) if use["role"] == "story_voice" else None,
                "verified_retail_archive": arc[0] if arc else None, "verified_retail_member": arc[1] if arc else None,
            })
    assert not ordinary
    assert len(verified) == len({r["use_id"] for r in verified}) == 642
    return verified


def pcm_content(payload, ffmpeg):
    pcm = subprocess.run(
        [ffmpeg, "-hide_banner", "-nostdin", "-loglevel", "error", "-xerror", "-f", "ogg", "-i", "pipe:0",
         "-map", "0:a:0", "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1"],
        capture_output=True, input=payload, check=True, timeout=20,
    )
    assert not pcm.stderr and pcm.stdout and len(pcm.stdout) % 2 == 0 and any(pcm.stdout)
    return pcm.stdout


def voice_content(archive, member, ffmpeg):
    with ArcFile(ORIGINAL / archive) as source:
        entry, = (e for e in source.entries if e.name == member)
        raw = source.read(entry)
    info = parse_bw(raw, verify_crc=True)
    assert info["kind"] == "ogg" and not info["crc_bad"] and not info["warnings"]
    assert info["samples"] == info["granule"] > 0
    pcm = pcm_content(info["payload"], ffmpeg)
    assert not len(pcm) % (2 * info["channels"])
    return {
        "archive_member_index": entry.index, "archive_member_offset": entry.offset,
        "raw_bytes": len(raw), "raw_sha256": sha(raw), "ogg_bytes": len(info["payload"]),
        "ogg_sha256": sha(info["payload"]), "bw_samples_per_channel": info["samples"],
        "sample_rate_hz": info["sample_rate"], "channels": info["channels"],
        "ogg_pages": info["pages"], "ogg_crc": "all_pages_verified",
        "pcm_s16le_sha256": sha(pcm), "pcm_samples_per_channel": len(pcm) // (2 * info["channels"]),
        "bw_floor_milliseconds": info["samples"] * 1000 // info["sample_rate"],
        "status": "offline_decode_nonzero_pcm",
    }


def same_name_candidates(missing):
    hits = defaultdict(list)
    with sqlite3.connect(f"{SOURCE_DB.as_uri()}?mode=ro&immutable=1", uri=True) as db:
        for source, key, kind, name, presence, entity in db.execute(
            "SELECT source,asset_key,kind,name,presence,entity_id FROM asset ORDER BY source,asset_key"
        ):
            token = normalized(name)
            if token in missing:
                hits[token].append({
                    "source": source, "asset_key": key, "kind": kind, "name": name,
                    "presence": presence, "entity_id": entity,
                })
    return hits


def stock_members():
    # Examine indexed names from every original installation ARC, including non-voice banks.
    map_by_name = defaultdict(list)
    archive_counts = {}
    for path in sorted(ORIGINAL.glob("*.arc")):
        with ArcFile(path) as arc:
            archive_counts[path.name] = len(arc.entries)
            for entry in arc.entries:
                map_by_name[normalized(entry.name)].append((path.name, entry.name))
    return map_by_name, archive_counts


def find_tool(executable, fallback=None):
    path = shutil.which(executable)
    if not path and fallback and Path(fallback).is_file():
        path = fallback
    if not path:
        raise FileNotFoundError(executable)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="create result files in this version; refuses overwrite")
    parser.add_argument("--sevenzip", default=None)
    parser.add_argument("--ffmpeg", default=None)
    args = parser.parse_args()
    sevenzip = args.sevenzip or find_tool("7z.exe", "C:/Program Files/7-Zip/7z.exe")
    ffmpeg = args.ffmpeg or find_tool("ffmpeg.exe")
    assert digest(NP / "逐场索引.jsonl") == LOCKED["base_index"]
    assert digest(LOOKUP) == LOCKED["archive_lookup"]
    assert digest(SOURCE_DB) == LOCKED["source_index"]
    files, disc_archives, copies, engine, hvl, retail_hvl_banks, update_hvl_banks = archive_inputs(sevenzip)
    native, installed_counts = stock_members()
    stock_voice = {}
    for arc in disc_archives:
        if arc.name in VOICE_ARCHIVES:
            for name in arc.members:
                token = normalized(name)
                assert token not in stock_voice and (arc.name, name) in native[token]
                stock_voice[token] = (arc.name, name)
    assert len(stock_voice) == 927
    calls = original_voice_rows(stock_voice)
    missing_keys = {normalized(row["requested_name"]) for row in calls if not row["verified_retail_archive"]}
    same_name_hits = same_name_candidates(missing_keys)
    disc_names = {normalized(name) for arc in disc_archives for name in arc.members}
    loose_names = {normalized(path.name) for path in ORIGINAL.iterdir() if path.is_file()}
    assert not missing_keys.intersection(disc_names | native.keys() | loose_names)
    decode = {}
    for row in calls:
        archive, member = row["verified_retail_archive"], row["verified_retail_member"]
        if archive:
            token = (archive, member)
            if token not in decode:
                decode[token] = voice_content(archive, member, ffmpeg)
            row["offline_playability"] = decode[token]
            row["availability"] = "original_disc_payload_matches_installed_bytes"
            row["lookup_rule"] = "np.voice.1a8.present"
        else:
            row["offline_playability"] = None
            row["availability"] = "absent_from_verified_retail_and_local_originals"
            row["lookup_rule"] = "np.voice.1a8.first_miss"
        row["same_name_index_findings"] = same_name_hits[normalized(row["requested_name"])] if not archive else []
    counts = Counter((r["request_kind"], bool(r["verified_retail_archive"])) for r in calls)
    assert counts == {("story_voice", False): 573, ("story_voice", True): 68, ("ending_voice", False): 1}
    assert len(missing_keys) == 563 and len(decode) == 68
    summary = {
        "version": "np-r02", "base_index_sha256": LOCKED["base_index"],
        "source_index_sha256": LOCKED["source_index"],
        "source_disc": {"path": str(DISC), "sha256": digest(DISC), "file_count": len(files),
                        "original_pe_sha256": engine, "stock_hvl_sha256": hvl, "hvl_voice_entries": retail_hvl_banks,
                        "archives": [{"name": a.name, "bytes": a.size, "sha256": a.checksum, "members": len(a.members)}
                                     for a in disc_archives]},
        "base_installation": {"path": str(ORIGINAL), "naming_lookup_pins": installed_counts,
                              "locally_patched_exe_sha256": digest(ORIGINAL / "NavelPlus.exe")},
        "update_101": {"path": str(UPDATE), "files": {p.name: digest(p) for p in sorted(UPDATE.iterdir()) if p.is_file()},
                       "hvl_voice_entries": update_hvl_banks,
                       "supplies_voice_archives": False},
        "copies": {key: {"path": str(COPIES[key]), "voice_archives": hashes} for key, hashes in copies.items()},
        "ordinary_sites": 641, "ending_sites": 1, "present_sites": 68, "missing_sites": 574,
        "missing_distinct_names": len(missing_keys), "verified_offline_decodes": len(decode),
        "by_missing_name_prefix": dict(sorted(Counter(re.match(r"[a-z_]+", name).group() for name in missing_keys).items())),
        "sibling_index_same_normalized_names": dict(sorted(same_name_hits.items())),
        "reviewed_lookup": {"receipt": str(LOOKUP), "sha256": digest(LOOKUP), "review": str(LOOKUP_REVIEW),
                            "review_sha256": digest(LOOKUP_REVIEW)},
        "decoder": {"executable_sha256": digest(Path(ffmpeg)),
                    "version": subprocess.check_output([ffmpeg, "-version"], text=True, encoding="utf-8").splitlines()[0]},
    }
    summary["use_manifest_sha256"] = write_artifact("原语音用点.jsonl", "".join(compact(r) + "\n" for r in calls), args.write)
    receipt = write_artifact("原语音回执.json", json.dumps(summary, ensure_ascii=False, indent=2) + "\n", args.write)
    print(compact({"ordinary": 641, "ending": 1, "missing": 574, "offline_decode": 68, "receipt_sha256": receipt}))


if __name__ == "__main__":
    main()
