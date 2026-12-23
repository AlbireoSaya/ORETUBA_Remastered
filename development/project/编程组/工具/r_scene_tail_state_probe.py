#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only PE fact probe for the original ORETUBAR.EXE global 0x530EB0.

Outputs only:
  * PE identity: basename, SHA-256, image base, machine, optional magic.
  * Target section, RVA, file offset, initialized u32, section writable flag.
  * Executable-section absolute-dword occurrence addresses and count.

It never writes, patches, executes, or dumps original bytes, scripts, assets,
logs or credentials.  The only PE payload-derived number emitted is the
required 32-bit initialized value at 0x530EB0.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

TARGET_VA = 0x530EB0
TARGET_SHA256 = "b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33"
PROBE_VERSION = "r-scene-tail-state-probe/1"

IMAGE_SCN_MEM_EXECUTE = 0x20000000
IMAGE_SCN_MEM_WRITE = 0x80000000


try:
    import pefile  # type: ignore
except Exception:
    pefile = None


class Section:
    __slots__ = ("name", "va", "vsize", "raw_size", "raw_ptr", "chars")

    def __init__(self, name, va, vsize, raw_size, raw_ptr, chars):
        self.name = name
        self.va = int(va)
        self.vsize = int(vsize)
        self.raw_size = int(raw_size)
        self.raw_ptr = int(raw_ptr)
        self.chars = int(chars)

    @property
    def span(self):
        return max(self.vsize, self.raw_size)

    @property
    def executable(self):
        return bool(self.chars & IMAGE_SCN_MEM_EXECUTE)

    @property
    def writable(self):
        return bool(self.chars & IMAGE_SCN_MEM_WRITE)


def _parse_manual(data):
    if len(data) < 0x40 or data[:2] != b"MZ":
        raise ValueError("not an MZ image")
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    if e_lfanew + 24 > len(data) or data[e_lfanew:e_lfanew + 4] != b"PE\0\0":
        raise ValueError("not a PE image")
    coff = e_lfanew + 4
    machine, nsec, _ts, _sym, _nsym, opt_size, _chars = struct.unpack_from(
        "<HHIIIHH", data, coff
    )
    opt = coff + 20
    magic = struct.unpack_from("<H", data, opt)[0]
    if magic == 0x10B:
        image_base = struct.unpack_from("<I", data, opt + 28)[0]
    elif magic == 0x20B:
        image_base = struct.unpack_from("<Q", data, opt + 24)[0]
    else:
        raise ValueError("unsupported optional-header magic 0x%x" % magic)
    sec_off = opt + opt_size
    sections = []
    for i in range(nsec):
        off = sec_off + i * 40
        if off + 40 > len(data):
            raise ValueError("truncated section table")
        name = data[off:off + 8].rstrip(b"\0").decode("ascii", "replace")
        vsize, va, raw_size, raw_ptr = struct.unpack_from("<IIII", data, off + 8)
        chars = struct.unpack_from("<I", data, off + 36)[0]
        sections.append(Section(name, va, vsize, raw_size, raw_ptr, chars))
    return image_base, machine, magic, sections


def _parse_pefile(path):
    pe = pefile.PE(str(path), fast_load=True)
    try:
        image_base = int(pe.OPTIONAL_HEADER.ImageBase)
        machine = int(pe.FILE_HEADER.Machine)
        magic = int(pe.OPTIONAL_HEADER.Magic)
        sections = []
        for s in pe.sections:
            name = s.Name.rstrip(b"\0").decode("ascii", "replace")
            sections.append(
                Section(
                    name,
                    s.VirtualAddress,
                    s.Misc_VirtualSize,
                    s.SizeOfRawData,
                    s.PointerToRawData,
                    s.Characteristics,
                )
            )
        return image_base, machine, magic, sections
    finally:
        pe.close()


def _section_for_rva(sections, rva):
    for s in sections:
        if s.va <= rva < s.va + s.span:
            return s
    return None


def _read_u32(data, sections, rva):
    s = _section_for_rva(sections, rva)
    if s is None:
        return None
    delta = rva - s.va
    if delta < s.raw_size and s.raw_ptr != 0:
        off = s.raw_ptr + delta
        if off < 0 or off + 4 > len(data):
            return None
        return struct.unpack_from("<I", data, off)[0], off, 1, s
    # VirtualSize growth beyond raw data is loader zero-fill (BSS).
    return 0, None, 0, s


def _scan_exec_refs(data, sections, image_base, target_va):
    pattern = struct.pack("<I", target_va)
    found = []
    for s in sections:
        if not s.executable or s.raw_size <= 0 or s.raw_ptr <= 0:
            continue
        raw = data[s.raw_ptr:s.raw_ptr + s.raw_size]
        start = 0
        while True:
            idx = raw.find(pattern, start)
            if idx < 0:
                break
            rva = s.va + idx
            found.append(
                {
                    "va": image_base + rva,
                    "va_hex": "0x%08X" % (image_base + rva),
                    "rva": rva,
                    "rva_hex": "0x%08X" % rva,
                    "section": s.name,
                    "dword_offset_in_section": idx,
                }
            )
            start = idx + 1
    found.sort(key=lambda x: x["va"])
    return found


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _tjs_block(facts):
    g = facts["global530EB0"]
    refs = facts["references"]["occurrence_vas"]
    ref_text = ", ".join(str(v) for v in refs)
    file_offset = g["file_offset"] if g["file_offset"] is not None else -1
    return (
        "// @B117_PE_FACTS_BEGIN@\n"
        "// Generated by r_scene_tail_state_probe.py from ORETUBAR.EXE SHA256 %s.\n"
        "// Facts only: section/RVA/file offset/initialized u32 and executable-section\n"
        "// absolute-dword occurrence addresses. No original bytes or strings.\n"
        "var RSceneTailPeFacts = %%[\n"
        "    source: 'ORETUBAR.EXE',\n"
        "    sha256: '%s',\n"
        "    global530EB0: %%[\n"
        "        va: %d,\n"
        "        va_hex: '%s',\n"
        "        section: '%s',\n"
        "        rva: %d,\n"
        "        file_offset: %d,\n"
        "        initialized: %d,\n"
        "        value_u32: %d,\n"
        "        value_hex: '%s',\n"
        "        writable: %d,\n"
        "        reference_count: %d,\n"
        "        reference_vas: [%s]\n"
        "    ]\n"
        "];\n"
        "// @B117_PE_FACTS_END@\n"
    ) % (
        facts["pe"]["sha256"],
        facts["pe"]["sha256"],
        g["va"],
        g["va_hex"],
        g["section"],
        g["rva"],
        file_offset,
        g["initialized"],
        g["value_u32"],
        g["value_hex"],
        g["writable"],
        facts["references"]["count"],
        ref_text,
    )


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pe", required=True, help="path to ORETUBAR.EXE (read-only)")
    ap.add_argument("--json", default="", help="optional JSON output path")
    ap.add_argument("--tjs", default="", help="optional generated TJS facts path")
    ap.add_argument("--inline-block", action="store_true", help="also print the TJS facts block")
    ap.add_argument("--expect-sha256", default=TARGET_SHA256)
    args = ap.parse_args(argv)

    path = Path(args.pe)
    if not path.is_file():
        print(json.dumps({"ok": False, "code": "PE_NOT_FOUND", "name": path.name}))
        return 1

    data = path.read_bytes()
    actual_sha = _sha256_file(path)
    if args.expect_sha256 and actual_sha.lower() != args.expect_sha256.lower():
        out = {
            "ok": False,
            "code": "PE_SHA256_MISMATCH",
            "pe": {"name": path.name, "sha256": actual_sha},
            "expected_sha256": args.expect_sha256,
        }
        text = json.dumps(out, ensure_ascii=False, indent=2)
        print(text)
        if args.json:
            Path(args.json).write_text(text + "\n", encoding="utf-8")
        return 2

    parser = "pefile" if pefile is not None else "manual"
    try:
        if pefile is not None:
            image_base, machine, magic, sections = _parse_pefile(path)
        else:
            image_base, machine, magic, sections = _parse_manual(data)
    except Exception as exc:
        print(json.dumps({"ok": False, "code": "PE_PARSE_FAILED", "message": str(exc)}))
        return 3

    rva = TARGET_VA - image_base
    read = _read_u32(data, sections, rva)
    if read is None:
        print(
            json.dumps(
                {
                    "ok": False,
                    "code": "TARGET_RVA_NOT_IN_SECTION",
                    "target_va": TARGET_VA,
                    "target_va_hex": "0x%08X" % TARGET_VA,
                    "image_base": image_base,
                    "rva": rva,
                }
            )
        )
        return 4
    value, file_offset, initialized, section = read

    refs = _scan_exec_refs(data, sections, image_base, TARGET_VA)
    facts = {
        "ok": True,
        "probe": PROBE_VERSION,
        "pe": {
            "name": path.name,
            "sha256": actual_sha,
            "sha256_match": True,
            "parser": parser,
            "image_base": image_base,
            "image_base_hex": "0x%08X" % image_base,
            "machine": "0x%04X" % machine,
            "optional_magic": "0x%03X" % magic,
        },
        "global530EB0": {
            "va": TARGET_VA,
            "va_hex": "0x%08X" % TARGET_VA,
            "rva": rva,
            "rva_hex": "0x%08X" % rva,
            "section": section.name,
            "section_characteristics": "0x%08X" % section.chars,
            "writable": 1 if section.writable else 0,
            "executable": 1 if section.executable else 0,
            "initialized": initialized,
            "file_offset": file_offset,
            "value_u32": value,
            "value_hex": "0x%08X" % value,
        },
        "references": {
            "scan": "executable_sections_absolute_dword",
            "target_va": TARGET_VA,
            "target_va_hex": "0x%08X" % TARGET_VA,
            "count": len(refs),
            "occurrence_vas": [r["va"] for r in refs],
            "occurrences": refs,
        },
    }

    text = json.dumps(facts, ensure_ascii=False, indent=2)
    print(text)
    if args.json:
        Path(args.json).write_text(text + "\n", encoding="utf-8")
    if args.tjs:
        Path(args.tjs).write_text(_tjs_block(facts), encoding="utf-8")
    if args.inline_block:
        print(_tjs_block(facts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
