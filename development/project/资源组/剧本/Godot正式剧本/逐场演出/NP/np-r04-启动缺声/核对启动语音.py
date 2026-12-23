"""Verify MakerLogo sound choice and the original missing-file branch."""

import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
R02 = HERE.parent / "np-r02"
sys.path.insert(0, str(R02))
from 核验原语音 import ArcFile, BACKUP, LOCAL, LOOKUP, ORIGINAL, SEM, UPDATE, compact, digest, read, sha
from bgi_arc import dsc_decompress
from bw_decode import parse_bw

DISC_EVIDENCE = LOCAL / "临时/five-source-used-assets-20261122/NP/parts/disc-revision/summary.json"
BOOT_REVIEW = SEM / "np-20261121-review/boot-movie-lifecycle-r01/review.md"
NAMES = ["SP_SKR_1007", "SP_ASU_1005", "SP_TUB_1005"]


def u32(raw, file):
    return struct.unpack_from("<I", raw, file)[0]


def member(archive, name):
    with ArcFile(archive) as file:
        row, = (x for x in file.entries if x.name == name)
        return dsc_decompress(file.read(row))


def source_code(raw, base, offsets):
    return {f"0x{code:X}": f"0x{u32(raw, base + code):X}" for code in offsets}


def original_candidates(stock, summary, expected_raw):
    base = 28 + u32(stock, 28)
    assert base == 0x40
    actual = []
    for pc in summary["literal_producer_CODEs"]:
        assert u32(stock, base + pc) == 3
        pointer = u32(stock, base + pc + 4) + base
        actual.append(stock[pointer:stock.index(0, pointer)].decode("ascii"))
    assert actual == summary["declared_candidates"] == NAMES
    voice, wait = summary["voice_queue_CODE"], summary["op_wait_CODE"]
    assert u32(stock, base + voice) == 0x1AE and u32(stock, base + wait) == 0x27F
    assert u32(stock, base + wait - 8) == 0 and u32(stock, base + wait - 4) == summary["op_wait_argument"]
    for code, opcode in expected_raw.items():
        assert u32(stock, base + code) == opcode
    return {**summary, "original_script_sha256": sha(stock),
            "raw_opcode_witness": source_code(stock, base, [*expected_raw, voice, wait])}


def voice_inventory(installed, aliases):
    hits = {name: [] for name in NAMES}
    wanted = {name.casefold(): name for name in NAMES}
    for path in installed:
        with ArcFile(path) as arc:
            for entry in arc.entries:
                name = wanted.get(entry.name.casefold())
                if not name:
                    continue
                host = {"archive": path.name, "member": entry.name, "member_index": entry.index,
                        "in_original_boot_lookup_group": path.name in aliases}
                if host["in_original_boot_lookup_group"]:
                    payload = arc.read(entry)
                    bw = parse_bw(payload, verify_crc=True)
                    assert bw["kind"] == "ogg" and not bw["crc_bad"]
                    host.update({"original_sha256": sha(payload), "ogg_sha256": sha(bw["payload"])})
                hits[name].append(host)
    assert hits["SP_ASU_1005"] == hits["SP_TUB_1005"] == []
    assert [r["archive"] for r in hits["SP_SKR_1007"]] == ["data04100.arc"]
    return hits


def main():
    assert sys.argv[1:] in ([], ["--write"])
    voice_receipt = R02 / "原语音回执.json"
    pinned = read(voice_receipt)
    comp = read(DISC_EVIDENCE)
    assert digest(LOOKUP) == pinned["reviewed_lookup"]["sha256"]
    assert pinned["update_101"]["files"] == {p.name: digest(p) for p in sorted(UPDATE.iterdir()) if p.is_file()}
    installed = sorted(ORIGINAL.glob("*.arc"))
    names = {a["name"] for a in pinned["source_disc"]["archives"]}
    assert names == {p.name for p in installed} and len(names) == 16
    # r02 compared the optical disc bytes with these files. Its single edited
    # archive is verified independently here against both revision fingerprints.
    versions = {"dvd": BACKUP / "v100原件/data01100.arc", "v101": ORIGINAL / "data01100.arc"}
    assert {rev: digest(arc) for rev, arc in versions.items()} == comp["archive_sha256"]
    sem = {}
    for revision, path in versions.items():
        raw = member(path, "makerlogo")
        assert sha(raw) == comp["member_table"]["makerlogo"][revision]["script_sha256"]
        expected = {0x3C: 0x9, 0x200: 0x8} if revision == "dvd" else {
            0x114: 0xE3, 0x148: 0xA0, 0x18C: 0x30, 0x1C8: 0xA0,
            0x1F4: 0x18, 0x21C: 0xE2, 0x420: 0x1AA, 0x438: 0x1A2,
        }
        sem[revision] = original_candidates(raw, comp["makerlogo_selector"][revision], expected)
    lookup = read(LOOKUP)["direct_prior_cases"]["makerlogo_prior_sound_preflight"]
    for name in NAMES[1:]:
        first = lookup[f"{name}:reply_0"]
        second = lookup[f"{name}:reply_1"]
        assert first["application_event"] == [0, 0x7FFF, 0] and second["application_event"] is None
        assert not first["reachable_queue_call"] and not second["reachable_queue_call"]
    voice_groups = {"data04100.arc", "data04300.arc", "data04600.arc"}
    hits = voice_inventory(installed, voice_groups)
    result = {
        "revision": "np-r04-启动缺声", "instances": sem, "original_inventory": hits,
        "verified_retail_and_installed_archive_count": len(names),
        "patch_files": pinned["update_101"]["files"], "branch_observations_controlled_source": lookup,
        "branch_lookup_origin": ["scrsnd._bp FILE 0x1EEC", "scrdrv._bp FILE 0x85E/0x878"],
        "confirmation_FILE": ["scrdrv._bp", 0x89A], "branch_return_without_start_FILE": ["scrsnd._bp", 0x1F45],
        "cancellation_signal": {"application_event": [0, 0x7FFF, 0], "guard": "DWORD 0x42C in original event consumer"},
        "logo_movie_wait_after_overlay_begins": {
            "CODE": 0x3F4, "arg": 1, "normal_input_return": 0, "input_retirement_CODEs": [0x420, 0x438],
            "natural_end_return": 1, "normal_continuation_CODE": 0x454,
        },
        "inputs": {str(path): digest(path) for path in (voice_receipt, DISC_EVIDENCE, BOOT_REVIEW, LOOKUP)},
        "scope": "fixed original source and controlled prior observations; actual original window observations are recorded separately",
    }
    path = HERE / "原版启动缺声复核.json"
    data = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if sys.argv[1:] == ["--write"]:
        with path.open("xb") as stream:
            stream.write(data)
    else:
        assert path.read_bytes() == data
    print(compact({"retail_banks": 3, "voices_present": 1, "voices_missing": 2, "receipt_sha256": sha(data)}))


if __name__ == "__main__":
    main()
