"""Check voice differences between two pinned NP source revisions."""

import gzip
import json
from collections import defaultdict
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
R02 = HERE.parent / "np-r02"
sys.path.insert(0, str(R02))
from 核验原语音 import ArcFile, BACKUP, LOCAL, ORIGINAL, compact, digest, read, rows, sha
from bgi_arc import dsc_decompress

PAIRS = LOCAL / "临时/five-source-used-assets-20261122/NP/parts/disc-revision"
VERSION_FILES = {"dvd": BACKUP / "v100原件/data01100.arc", "v101": ORIGINAL / "data01100.arc"}


def source_member(archive, member):
    with ArcFile(archive) as arc:
        source, = (r for r in arc.entries if r.name == member)
        return dsc_decompress(arc.read(source))


def identifier_at(raw, file_operand, base):
    opcode, pointer = struct.unpack_from("<II", raw, file_operand)
    assert opcode == 3
    start = base + pointer
    return raw[start:raw.index(0, start)].decode("ascii")


def from_comparator(record):
    if not record:
        return []
    return [asset for asset in record.get("assets", []) if asset["lookup_group"] == "data04xxx.arc"]


def name_counts(calls, names):
    return {"ordinary": sum(kind == "ordinary" for kind, _ in calls),
            "ending": sum(kind == "ending" for kind, _ in calls),
            "asset_hit": sum(name.casefold() in names for _, name in calls),
            "asset_miss": sum(name.casefold() not in names for _, name in calls)}


def main():
    assert sys.argv[1:] in ([], ["--write"])
    r02 = read(R02 / "原语音回执.json")
    summary = read(PAIRS / "summary.json")
    with gzip.open(PAIRS / "paired-sites.json.gz", "rt", encoding="utf-8") as stream:
        paired = json.load(stream)["changed_members"]
    assert {rev: digest(path) for rev, path in VERSION_FILES.items()} == summary["archive_sha256"]
    assert summary["archive_sha256"]["dvd"] == next(a["sha256"] for a in r02["source_disc"]["archives"]
                                                    if a["name"] == "data01100.arc")
    assert digest(R02 / "原语音用点.jsonl") == r02["use_manifest_sha256"]
    arc_names = {}
    for archive in ("data04100.arc", "data04300.arc", "data04600.arc"):
        with ArcFile(ORIGINAL / archive) as source:
            arc_names.update({entry.name.casefold(): archive for entry in source.entries})
    assert len(arc_names) == 927
    np_calls = defaultdict(list)
    for call in rows(R02 / "原语音用点.jsonl"):
        np_calls[call["scene"].rsplit(":", 1)[1]].append(call)
    calls = {rev: [] for rev in VERSION_FILES}
    changes = []
    for member, manifest in sorted(np_calls.items()):
        target = {r["site"]["CODE"]: r["requested_name"] for r in manifest}
        if member not in paired:
            assert summary["member_table"][member]["dvd"]["script_sha256"] == summary["member_table"][member]["v101"]["script_sha256"]
            assert member != "end_oretuba"
            for name in target.values():
                for rev in calls:
                    calls[rev].append(("ordinary", name))
            continue
        observed = {}
        for pair in paired[member]:
            by_rev = {}
            for rev in calls:
                requests = from_comparator(pair.get(rev))
                assert len(requests) <= 1
                if not requests:
                    by_rev[rev] = None
                    continue
                src, asset = pair[rev], requests[0]
                name = asset["requested"]
                expected_archive = arc_names.get(name.casefold())
                assert asset["availability"] == ("hit" if expected_archive else "missing")
                kind = "ending" if member == "end_oretuba" else "ordinary"
                calls[rev].append((kind, name))
                by_rev[rev] = {"name": name, "CODE": src["CODE"], "FILE": src["FILE"], "archive": expected_archive}
                if rev == "v101":
                    observed[src["CODE"]] = name
            if (by_rev["dvd"] or {}).get("name") != (by_rev["v101"] or {}).get("name"):
                changes.append({"member": member, **by_rev})
        assert observed == target, member
    assert len(changes) == 3
    for change in changes:
        member = change["member"]
        for rev, path in VERSION_FILES.items():
            raw = source_member(path, member)
            assert sha(raw) == summary["member_table"][member][rev]["script_sha256"]
            request = change[rev]
            if member == "a06_a0":
                base, file = 0x40, request["FILE"]
                assert request["CODE"] + base == file
                assert struct.unpack_from("<I", raw, file)[0] == 0x1C
                assert identifier_at(raw, file-8, base) == "_PlayVoice"
                assert identifier_at(raw, file-44, base) == request["name"]
                assert struct.unpack_from("<I", raw, file+72)[0] == 0x140
                body_word, body_pointer = struct.unpack_from("<II", raw, file+64)
                assert body_word == 3
                start = base + body_pointer
                request["paired_print_literal_sha256"] = sha(raw[start:raw.index(0, start)])
            else:
                assert member == "end_oretuba"
                if rev == "dvd":
                    assert "1A8" not in summary["member_table"][member][rev]["opcode_counts_excluding_line_markers"]
                    assert struct.unpack_from("<I", raw, 0x50 + 0x278)[0] == 0x111
                else:
                    assert request["FILE"] == 0x50 + 0x290
                    assert struct.unpack_from("<I", raw, request["FILE"])[0] == 0x1A8
                    assert identifier_at(raw, request["FILE"]-16, 0x50) == request["name"]
        if member == "a06_a0":
            assert change["dvd"]["paired_print_literal_sha256"] == change["v101"]["paired_print_literal_sha256"]
    result = {rev: name_counts(voice_calls, arc_names) for rev, voice_calls in calls.items()}
    assert result == {"dvd": {"ordinary": 641, "ending": 0, "asset_hit": 68, "asset_miss": 573},
                      "v101": {"ordinary": 641, "ending": 1, "asset_hit": 68, "asset_miss": 574}}
    receipt = {"revision": "np-r03-原盘差量", "counts": result, "changes": changes,
               "identical_payload_bank": sorted(set(arc_names.values())),
               "source_archives": summary["archive_sha256"],
               "comparator": {str(p): digest(p) for p in (PAIRS / "summary.json", PAIRS / "paired-sites.json.gz")},
               "r02_manifest_sha256": r02["use_manifest_sha256"]}
    path = HERE / "两版语音原位差量.json"
    data = (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if sys.argv[1:] == ["--write"]:
        with path.open("xb") as stream:
            stream.write(data)
    else:
        assert path.read_bytes() == data
    print(compact({"counts": result, "receipt_sha256": sha(data)}))


if __name__ == "__main__":
    main()
