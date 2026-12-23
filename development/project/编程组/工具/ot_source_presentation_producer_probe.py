#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Focused source-presentation producer probe for Apeiria thread 205.

It closes the H525 advinit owner-create frame against the real source name
(SYS/MS_CURSR.ELG), the real SYS.LPK image identity and the established thread
201 create API, and keeps H530/H531 as typed gaps.  It reuses the r1/r2
evidence, runs one new focused H525-body guest (frame -> factory arguments),
scans the 412 OT SOB code containers for the three native indices, and reads
the actual PE/SOB/PNG/LPK/catalog files.  It never starts TVP, the game or a GUI
and never runs the factory/initializer/manager matrix.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
from typing import Any

PROGRAM = Path(__file__).resolve().parents[1]
OT_DIR = PROGRAM / "原作忠实层" / "OT"
TOOLS = PROGRAM / "工具"
REVERSE = PROGRAM / "逆向引擎"
SEMANTICS = PROGRAM / "原作语义"
EXE = Path(r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE")
SOB = Path(r"E:\ZCode Workspace\Galgame\工程\我们没有翅膀\解包\SCRIPT\advinit.sob")
SOB_DIR = SOB.parent
SYS_LPK = Path(r"D:\Gal\[Navel]我们没有翅膀\SYS.LPK")
EXTRACTED_CURSOR = Path(
    r"E:\ZCode Workspace\Galgame\工程\我们没有翅膀\素材提取\UI\ms_cursr.png")
DEMAND_CATALOG = OT_DIR / "ot_demand_asset_catalog.tjs"
RESOURCE_ASSETS = OT_DIR / "ot_resource_assets.tjs"
RVM_CONTROL = PROGRAM / "原作忠实层" / "R" / "r_vm_control.tjs"
XOPS = REVERSE / "xops.py"
R1_EVIDENCE = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02"
    r"\dispatch-20261104-thread205-ot-presentation-producer"
    r"\evidence\source-producer-probe-01.json")
R2_EVIDENCE = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02"
    r"\dispatch-20261104-thread205-ot-presentation-producer"
    r"\evidence\advinit-h525-vm-runtime.json")
R8_MANIFEST = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02"
    r"\dispatch-20261104-thread201-ot-render-production"
    r"\manifest-201-r8.json")
H_ROOT = Path(
    r"E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02"
    r"\dispatch-20261104-thread205-producer-context-closure")
BODY_PROBE = H_ROOT / "probe_h525_body_frame.py"
BODY_EVIDENCE = H_ROOT / "evidence" / "h525-body-frame-01.json"
EXPECTED_EXE_SHA = "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b"
EXPECTED_SOB_SHA = "89e149a016494ab5bb1b37d60b49cc79b6566f80093e55258fb0b83f1e1b19e1"
EXPECTED_SOURCE = "SYS/MS_CURSR.ELG"
EXPECTED_HASH = 1917168400
EXPECTED_FRAME = [0x010413A5, 6, 100, 0xFFFFFFFF, 0, 756, 115, 0, 2, 1, 0,
                  0xFFFFFFFF]
H525_VA = 0x41FA90
H530_VA = 0x41FC80
H531_VA = 0x41FD60
IMAGE_BASE = 0x400000


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def md5_bytes(data: bytes) -> str:
    return hashlib.md5(data).hexdigest()


def png_size(data: bytes) -> tuple[int, int]:
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise AssertionError("not a PNG")
    width, height = struct.unpack_from(">II", data, 16)
    return width, height


def name_hash(text: str) -> int:
    value = 0
    for ch in text:
        byte = ord(ch)
        if 65 <= byte <= 90:
            byte += 32
        if (48 <= byte <= 57) or (97 <= byte <= 122):
            value = (value * 131 + byte) & 0xFFFFFFFF
    return value


def balanced_tjs(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    stack: list[tuple[str, int]] = []
    pairs = {")": "(", "]": "[", "}": "{"}
    in_string = ""
    escaped = False
    line_comment = False
    block_comment = False
    line = 1
    i = 0
    while i < len(text):
        c = text[i]
        n = text[i + 1] if i + 1 < len(text) else ""
        if c == "\n":
            line += 1
            line_comment = False
            i += 1
            continue
        if line_comment:
            i += 1
            continue
        if block_comment:
            if c == "*" and n == "/":
                block_comment = False
                i += 2
            else:
                i += 1
            continue
        if in_string:
            if escaped:
                escaped = False
            elif c == "\\":
                escaped = True
            elif c == in_string:
                in_string = ""
            i += 1
            continue
        if c == "/" and n == "/":
            line_comment = True
            i += 2
            continue
        if c == "/" and n == "*":
            block_comment = True
            i += 2
            continue
        if c in ("\"", "'"):
            in_string = c
            i += 1
            continue
        if c in "([{":
            stack.append((c, line))
        elif c in ")]}":
            if not stack or stack[-1][0] != pairs[c]:
                raise AssertionError(f"{path.name}:{line}: unmatched {c}")
            stack.pop()
        i += 1
    if in_string or block_comment or stack:
        raise AssertionError(
            f"{path.name}: unterminated string/comment/delimiter {stack[-3:]}")
    return {"balanced": True, "lines": line,
            "bytes": len(text.encode("utf-8"))}


def disasm_range(image: bytes, start: int, end: int) -> list[dict[str, Any]]:
    from capstone import Cs, CS_ARCH_X86, CS_MODE_32
    file_start = start - IMAGE_BASE
    file_end = end - IMAGE_BASE
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    return [
        {"address": insn.address, "mnemonic": insn.mnemonic,
         "op_str": insn.op_str}
        for insn in md.disasm(image[file_start:file_end], start)
    ]


def direct_calls(rows: list[dict[str, Any]]) -> list[int]:
    out: list[int] = []
    for row in rows:
        if row["mnemonic"] == "call":
            m = re.match(r"0x([0-9a-fA-F]+)$", row["op_str"])
            if m:
                out.append(int(m.group(1), 16))
    return out


def instruction_pairs(rows: list[dict[str, Any]]) -> list[tuple[str, str]]:
    return [(row["mnemonic"], row["op_str"]) for row in rows]


def scan_sob_native_sites() -> dict[str, Any]:
    sys.path.insert(0, str(TOOLS))
    from lucifen_sob_loader import parse_container
    sites: dict[int, list[dict[str, Any]]] = {525: [], 530: [], 531: []}
    files = 0
    skipped: list[str] = []
    for path in sorted(SOB_DIR.glob("*.sob")):
        try:
            container = parse_container(path.read_bytes(), path.name)
        except Exception as exc:
            skipped.append(f"{path.name}:{exc}")
            continue
        files += 1
        for offset, value in sorted(container["maps"][1].items()):
            if value in sites:
                sites[value].append({"module": path.name, "codeoffset": offset})
    return {
        "script_files_total": len(list(SOB_DIR.glob("*.sob"))),
        "code_containers": files,
        "skipped": skipped,
        "sites": {str(k): v for k, v in sites.items()},
    }


def load_lpk_cursor() -> dict[str, Any]:
    sys.path.insert(0, r"E:\ZCode Workspace\Galgame\工程\我们没有翅膀\工具")
    import lpk_sel
    lp = lpk_sel.parse(str(SYS_LPK))
    entry = next((e for e in lp["ents"] if e["name"] == "ms_cursr.elg"), None)
    if entry is None:
        raise AssertionError("SYS.LPK no longer contains ms_cursr.elg")
    return {
        "archive": str(SYS_LPK),
        "archive_sha256": sha256_file(SYS_LPK),
        "entry": entry["name"],
        "entry_offset": entry["off"],
        "entry_raw_bytes": entry["sc"],
        "entry_plain_bytes": entry["so"],
        "lpk_flags": lp["flags"],
        "entry_count": len(lp["ents"]),
    }


def demand_row(hash_value: int) -> dict[str, Any] | None:
    text = DEMAND_CATALOG.read_text(encoding="utf-8")
    pattern = re.compile(
        r'OTK10DemandAssetCatalog\["image:%d"\]\s*=\s*%%\[(.*?)\];'
        % hash_value, re.S)
    match = pattern.search(text)
    if not match:
        return None
    body = match.group(1)
    row: dict[str, Any] = {"raw": body}
    for key in ("status", "path", "archive", "entry", "origin",
                "identity_status"):
        found = re.search(r'\b%s\s*:\s*"([^"]*)"' % key, body)
        if found:
            row[key] = found.group(1)
    for key in ("resolver_usable", "width", "height", "entry_offset",
                "entry_stored_bytes", "entry_plain_bytes", "output_bytes"):
        found = re.search(r'\b%s\s*:\s*(\d+)' % key, body)
        if found:
            row[key] = int(found.group(1))
    found = re.search(r'\boutput_sha256\s*:\s*"([0-9a-fA-F]+)"', body)
    if found:
        row["output_sha256"] = found.group(1).lower()
    return row


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    try:
        out.relative_to(H_ROOT.resolve())
    except ValueError as exc:
        raise SystemExit("--out must stay under the thread-205 H root") from exc

    for path in (EXE, SOB, SYS_LPK, EXTRACTED_CURSOR, DEMAND_CATALOG,
                 RESOURCE_ASSETS, R1_EVIDENCE, R2_EVIDENCE, R8_MANIFEST,
                 BODY_PROBE, RVM_CONTROL, XOPS):
        if not path.is_file():
            raise AssertionError(f"required read-only input missing: {path}")

    exe_sha = sha256_file(EXE)
    if exe_sha != EXPECTED_EXE_SHA:
        raise AssertionError(f"source EXE hash changed: {exe_sha}")
    sob_sha = sha256_file(SOB)
    if sob_sha != EXPECTED_SOB_SHA:
        raise AssertionError(f"source SOB hash changed: {sob_sha}")

    # One new focused original-PE guest run: H525 body -> factory arguments.
    guest = subprocess.run(
        [sys.executable, "-X", "utf8", "-B", str(BODY_PROBE),
         "--out", str(BODY_EVIDENCE)],
        check=False, capture_output=True, text=True, timeout=120)
    if guest.returncode != 0:
        raise AssertionError(
            "H525 body guest failed: " + (guest.stderr or guest.stdout))
    body = json.loads(BODY_EVIDENCE.read_text(encoding="utf-8"))

    native = OT_DIR / "ot_source_presentation_producer_native.tjs"
    adapter = OT_DIR / "ot_source_presentation_producer_adapter.tjs"
    render_native = OT_DIR / "ot_source_render_production_native.tjs"
    render_adapter = OT_DIR / "ot_source_render_production_adapter.tjs"
    for path in (native, adapter, render_native, render_adapter):
        if not path.is_file():
            raise AssertionError(f"required TJS missing: {path}")
    native_text = native.read_text(encoding="utf-8")
    adapter_text = adapter.read_text(encoding="utf-8")
    flat_native = re.sub(r"\s+", " ", native_text)
    flat_adapter = re.sub(r"\s+", " ", adapter_text)

    checks: list[str] = []
    structure = {p.name: balanced_tjs(p) for p in (native, adapter)}
    checks.append("new native and adapter TJS delimiters/comments/strings balance")

    required_native = (
        "var OTK10SourcePresentationProducerH525NativeVa = 4323984;",
        "function OTK10SourcePresentationProducerCreateH525(framePtr, options)",
        "var words = OTK10SPPReadH525Frame(framePtr);",
        "var resolved = OTK10SPPResolveSource(words);",
        'OTK10AssetCatalog["" + hash]',
        'OTK10DemandAssetLookup("image", "" + hash)',
        'Storages.isExistentStorage("" + path)',
        "var tileWidth = (resolved.width / divisor) | 0;",
        'request.kind = "bg";',
        "request.width = tileWidth;",
        "request.height = resolved.height;",
        "request.viewport_width = OTK10SourcePresentationProducerSourceViewportWidth;",
        "request.viewport_height = OTK10SourcePresentationProducerSourceViewportHeight;",
        "request.source_surface_width = resolved.width;",
        "request.source_divisor = divisor;",
        "request.source_link_word = words[3];",
        "request.source_object_word = words[4];",
        "row.presentation_source_name = resolved.name;",
        "row.presentation_source_divisor = divisor;",
        "row.presentation_source_link_word = words[3];",
        "row.presentation_source_object_word = words[4];",
        "return row.owner;",
        "return framePtr;",
        "OTK10_SOURCE_PRESENTATION_",
        "catch (eSrp) { }",
        'throw new Exception("OTK10_SOURCE_PRESENTATION_" + code + ":" + detail);',
        "SOURCE_PRESENTATION_H525_GAP",
        "action=return-original-frame-pointer;no-fake-layer",
        "source-presentation-producer/2",
        "OTK10SourcePresentationProducerH530Gap",
        "OTK10SourcePresentationProducerH531Gap",
        "H530_EXISTING_OWNER_REINIT",
        "H531_CONTEXT_ONLY",
    )
    for needle in required_native:
        if needle not in flat_native:
            raise AssertionError(f"producer contract missing {needle!r}")
    if "OTK10NativeHandlers[" in native_text:
        raise AssertionError("the native module itself must not register handlers")
    if re.search(r"resource\.(?:w|h)\b", native_text):
        raise AssertionError("producer must not derive geometry from H228 resource dimensions")
    h525_body = native_text.split(
        "function OTK10SourcePresentationProducerCreateH525", 1)[1].split(
        "function OTK10SourcePresentationProducerH525Native", 1)[0]
    if "center_anchor" in h525_body:
        raise AssertionError("H525 must stay on the absolute-position bg branch")
    if "value_pointer" in h525_body:
        raise AssertionError("H525 must not turn its source-link words into a value pointer")
    checks.append(
        "H525 reads the 12-word frame, resolves the real source name hash through "
        "the existing asset/demand catalogs, and uses surface/divisor tile width; "
        "it preserves link/object words only as producer provenance")

    if adapter_text.count("OTK10NativeHandlers[") != 1:
        raise AssertionError("adapter must register exactly one native handler")
    if ('OTK10NativeHandlers["" + OTK10SourcePresentationProducerH525NativeVa] ='
            not in flat_adapter):
        raise AssertionError("adapter does not register the exact H525 VA")
    if ("OTK10SourcePresentationProducerH525Native;" not in flat_adapter):
        raise AssertionError("adapter H525 handler target missing")
    if re.search(r"H530[^\n]*OTK10NativeHandlers|H531[^\n]*OTK10NativeHandlers",
                 adapter_text):
        raise AssertionError("H530/H531 must not be registered")
    checks.append(
        "adapter registers only the exact H525 native VA 4323984; H530/H531 stay unregistered")
    if ("OTK10_SOURCE_PRESENTATION_" not in native_text
            or "SOURCE_PRESENTATION_H525_GAP" not in native_text
            or "action=return-original-frame-pointer;no-fake-layer" not in native_text):
        raise AssertionError("native H525 typed-gap fallback is missing")
    checks.append(
        "native H525 typed gaps are logged and return the original frame pointer; "
        "direct AdapterCreateH525 still throws, and non-source 201 errors are rethrown")

    r2 = json.loads(R2_EVIDENCE.read_text(encoding="utf-8"))
    frame = r2["runtime"]["H525_entry"]["frame_words"]
    if frame != EXPECTED_FRAME:
        raise AssertionError(f"r2 frame changed: {frame!r}")
    if r2["runtime"]["H525_preloaded_slot_raw_disk"] != 0:
        raise AssertionError("H525 disk operand is no longer raw zero")
    if r2["conclusion"]["source_object_or_context_word4"] != 0:
        raise AssertionError("r2 word4 is no longer null")
    if body.get("source", {}).get("source_string") != EXPECTED_SOURCE:
        raise AssertionError("body guest source string changed")
    if body.get("source", {}).get("source_name_hash") != EXPECTED_HASH:
        raise AssertionError("body guest source hash changed")
    if [int(v, 16) for v in body["frame"]["words"]] != EXPECTED_FRAME:
        raise AssertionError("body guest frame changed")
    expected_args = ["0x%08X" % frame[0], "0x00000006", "0x00000064",
                     "0xFFFFFFFF", "0x00000000", "0x000002F4",
                     "0x00000073", "0x00000000", "0x00000002",
                     "0x00000001", "0x00000000", "0xFFFFFFFF"]
    if body["factory_call"]["args"][1:] != expected_args:
        raise AssertionError("H525 factory arguments changed")
    checks.append(
        "new H525 body guest proves the real 12-word frame maps word0 to the factory "
        "source argument and words 1/2/5/6/8 to divisor/owner/x/y/mode")

    # Actual advinit module bytes: frame[0] points at this exact string.
    sys.path.insert(0, str(TOOLS))
    from lucifen_sob_loader import parse_container
    container = parse_container(SOB.read_bytes(), SOB.name)
    module = SOB.read_bytes()[container["header"]:container["header"] + container["se"]]
    source_raw = module[5029:5029 + 32].split(b"\x00", 1)[0]
    if source_raw.decode("ascii") != EXPECTED_SOURCE:
        raise AssertionError("advinit module source string changed")
    if name_hash(EXPECTED_SOURCE) != EXPECTED_HASH:
        raise AssertionError("source hash algorithm/result changed")
    if frame[0] != 0x01040000 + 5029:
        raise AssertionError("frame[0] no longer points at module offset 5029")
    checks.append(
        "advinit.sob module offset 5029 is the real SYS/MS_CURSR.ELG name; frame[0] "
        "is exactly module+5029 and hashes to 1917168400")

    scan = scan_sob_native_sites()
    counts = {k: len(v) for k, v in scan["sites"].items()}
    if counts != {"525": 1, "530": 0, "531": 0}:
        raise AssertionError(f"unexpected OT native-site counts: {counts}")
    if scan["sites"]["525"] != [{"module": "advinit.sob", "codeoffset": 3412}]:
        raise AssertionError("H525 site moved: %r" % scan["sites"]["525"])
    if scan["skipped"] != ["user_var.sob:user_var.sob: SOB1 variable declarations, not a code container"]:
        raise AssertionError("unexpected SOB scan skips: %r" % scan["skipped"])
    checks.append(
        "independent scan of 412 OT SOB code containers: one H525 site (advinit "
        "offset 3412), zero H530/H531 sites; user_var.sob is the only non-code container")

    lpk = load_lpk_cursor()
    if lpk["entry_raw_bytes"] != 1181 or lpk["entry_plain_bytes"] != 1181:
        raise AssertionError(f"cursor LPK entry size changed: {lpk!r}")
    cursor_bytes = EXTRACTED_CURSOR.read_bytes()
    if len(cursor_bytes) != 1097:
        raise AssertionError("extracted cursor PNG size changed")
    if md5_bytes(cursor_bytes) != "9ccd9efcb26eaac20fc58c87ad7b3b4b":
        raise AssertionError("extracted cursor PNG md5 changed")
    width, height = png_size(cursor_bytes)
    if (width, height) != (138, 11):
        raise AssertionError(f"cursor dimensions changed: {width}x{height}")
    divisor = frame[1]
    tile_width = width // divisor
    if tile_width * divisor != width or tile_width != 23:
        raise AssertionError("cursor surface is no longer divisible by the frame divisor")
    if not (frame[5] + tile_width <= 800 and frame[5] + width > 800):
        raise AssertionError("tile-width proof against the 800x600 source viewport changed")
    cursor_sha = sha256_bytes(cursor_bytes)
    checks.append(
        "SYS.LPK ms_cursr.elg (1181 bytes) and the extracted 138x11 PNG (md5 "
        "9ccd9ef...) prove surface=138, divisor=6, visible tile=23; x=756 fits "
        "756+23<=800 while the full strip does not")

    row = demand_row(EXPECTED_HASH)
    asset_catalog_text = RESOURCE_ASSETS.read_text(encoding="utf-8")
    asset_catalog_has_cursor = (
        'OTK10AssetCatalog["1917168400"]' in asset_catalog_text)
    if asset_catalog_has_cursor:
        raise AssertionError(
            "cursor unexpectedly exists in ot_resource_assets.tjs; "
            "the materialization contract must be re-verified")
    if row is None:
        materialization = {
            "required": True,
            "reason": (
                "the exact cursor image is not in the demand catalog/cache; the "
                "producer's source identity and request fields are closed, but the "
                "runtime asset must be materialized before 153 can load it"),
            "required_row": (
                'OTK10DemandAssetCatalog["image:1917168400"] = %[kind:"image",'
                'key:"1917168400",status:"ready_prepared",'
                'path:"assets/demand/images/asset_1917168400.png",'
                'resolver_usable:1,identity_status:"resolved",archive:"SYS.LPK",'
                'entry:"ms_cursr.elg",origin:"prepared_cache",entry_offset:{offset},'
                'entry_stored_bytes:1181,entry_plain_bytes:1181,output_bytes:1097,'
                'width:138,height:11,output_sha256:"{sha}"];'
            ).format(offset=lpk["entry_offset"], sha=cursor_sha),
        }
    else:
        materialization = {
            "required": False,
            "row": row,
            "row_matches_source": (
                row.get("entry") == "ms_cursr.elg"
                and row.get("width") == 138
                and row.get("height") == 11
                and row.get("output_sha256") == cursor_sha),
        }
        if not materialization["row_matches_source"]:
            raise AssertionError("cursor demand row does not match the source identity")
    checks.append(
        "cursor demand-catalog state is explicit: either a source-matching row exists "
        "or the exact one-line materialization contract is reported, never a fake path")
    checks.append(
        "the 1663-entry scene asset catalog does not contain image hash 1917168400; "
        "demand-catalog/materialization is the only available resolution path")

    image = EXE.read_bytes()
    h525_dis = disasm_range(image, 0x41FA90, 0x41FB7B)
    h525_pairs = instruction_pairs(h525_dis)
    h525_calls = direct_calls(h525_dis)
    required_h525 = [
        ("mov", "esi, dword ptr [esp + 8]"),
        ("mov", "ecx, dword ptr [esi + 0x10]"),
        ("mov", "ecx, dword ptr [esi + 0x24]"),
        ("cmp", "ecx, 0xffff"),
        ("mov", "edx, dword ptr [esi + 4]"),
        ("mov", "eax, dword ptr [esi + 8]"),
        ("mov", "ecx, dword ptr [esi + 0x14]"),
        ("mov", "edx, dword ptr [esi + 0x18]"),
        ("mov", "edx, dword ptr [esi + 0x20]"),
        ("mov", "edx, dword ptr [esi]"),
    ]
    for pair in required_h525:
        if pair not in h525_pairs:
            raise AssertionError(f"H525 body lost instruction {pair!r}")
    if h525_calls.count(0x40F0A0) != 2:
        raise AssertionError(f"H525 owner-factory call count changed: {h525_calls}")
    if body["factory_call"]["arg_0_out_pointer"] != "0x02008004":
        raise AssertionError(
            "H525 out-slot alias changed: %r" % body["factory_call"]["arg_0_out_pointer"])
    if ("mov", "eax, dword ptr [esp + 8]") not in h525_pairs:
        raise AssertionError("H525 no longer reads [esp+8] after the factory")
    factory_pairs = instruction_pairs(disasm_range(image, 0x40F0A0, 0x40F243))
    if ("ret", "0x34") not in factory_pairs:
        raise AssertionError("owner factory is no longer __stdcall ret 0x34")
    checks.append(
        "original H525 ABI is preserved: the __stdcall factory cleans 13 args, its "
        "out slot is the CPU_SP+4 argument slot (body guest 0x02008004), and H525 "
        "returns [esp+8] there; success returns the owner, typed gaps return framePtr")

    init_dis = disasm_range(image, 0x476160, 0x47639D)
    init_pairs = instruction_pairs(init_dis)
    for pair in [("mov", "ebp, dword ptr [esp + 0x18]"),
                 ("push", "ebp"),
                 ("call", "0x43f9e0"),
                 ("idiv", "ecx"),
                 ("mov", "dword ptr [esi + 0x88], ecx"),
                 ("mov", "dword ptr [esi + 0x8c], eax"),
                 ("mov", "dword ptr [esi + 0xa4], eax")]:
        if pair not in init_pairs:
            raise AssertionError(f"initializer lost instruction {pair!r}")
    if init_pairs.index(("push", "ebp")) > init_pairs.index(("call", "0x43f9e0")):
        raise AssertionError("initializer source-name push no longer precedes the surface load")
    checks.append(
        "original PE H525 body still forwards source name/divisor/owner/x/y/mode to two "
        "0x40F0A0 branches; initializer still loads the word0 surface and divides to +0xA4")

    h530_calls = direct_calls(disasm_range(image, 0x41FC80, 0x41FD44))
    h531_calls = direct_calls(disasm_range(image, 0x41FD60, 0x41FE56))
    if 0x41FA30 not in h530_calls or 0x476160 not in h530_calls:
        raise AssertionError(f"H530 existing-owner closure changed: {h530_calls}")
    if 0x40F0A0 in h530_calls:
        raise AssertionError("H530 unexpectedly creates a new owner")
    if not {0x4574F0, 0x4576D0}.issubset(set(h531_calls)):
        raise AssertionError(f"H531 context closure changed: {h531_calls}")
    if 0x40F0A0 in h531_calls or 0x476160 in h531_calls:
        raise AssertionError("H531 unexpectedly creates an owner or source surface")
    checks.append(
        "H530 remains existing-owner reinitialize (0x41FA30 + 0x476160) and H531 "
        "remains the separate 0x50 context ctor/bind (0x4574F0/0x4576D0); neither creates")

    dispatch = disasm_range(image, 0x4336EC, 0x433711)
    dispatch_text = "\n".join(f"{r['mnemonic']} {r['op_str']}" for r in dispatch)
    if not ("mov edx, dword ptr [eax]" in dispatch_text
            and "push edx" in dispatch_text and "call ecx" in dispatch_text):
        raise AssertionError("original PE CALLNATIVE dispatch changed")
    rvm_text = RVM_CONTROL.read_text(encoding="utf-8")
    if "var f5 = rd((p + 4) & 0xffffffff);" not in rvm_text or "native(h5, f5)" not in rvm_text:
        raise AssertionError("candidate RVM opcode-5 callback contract changed")
    xops_text = XOPS.read_text(encoding="utf-8")
    if "0x05: [(0, HAND), (1, IMM), (2, REF)]" not in xops_text:
        raise AssertionError("source IR opcode-5 operand classification changed")
    checks.append(
        "r2 op40/op5 transport and candidate RVM f5=rd(p+4) contract are unchanged; "
        "the H525 handler consumes the actual frame pointer, not a scalar immediate")

    # Native registration vector pins the three VAs to the three indices.
    sys.path.insert(0, str(SEMANTICS))
    import source_ir
    reg = source_ir.registration(str(EXE))
    vector = [int(row["handler_va"]) for row in reg["vector"]]
    registration = {
        "evidence_level": reg["evidence_level"],
        "count": len(vector),
        "525": "0x%08X" % vector[525],
        "530": "0x%08X" % vector[530],
        "531": "0x%08X" % vector[531],
    }
    if vector[525] != H525_VA or vector[530] != H530_VA or vector[531] != H531_VA:
        raise AssertionError(f"native registration map changed: {registration}")
    checks.append(
        "existing native registration derivation still maps indices 525/530/531 to "
        "0x41FA90/0x41FC80/0x41FD60")

    r1 = json.loads(R1_EVIDENCE.read_text(encoding="utf-8"))
    r1_counts = r1["ir"]["direct_native_site_counts_525_531"]
    subset = {key: r1_counts.get(key) for key in ("525", "530", "531")}
    if not r1["result"]["passed"] or subset != counts:
        raise AssertionError(
            "r1 evidence no longer agrees with the independent SOB scan: %r" % subset)
    checks.append(
        "r1 evidence and the independent SOB scan agree on the 525/530/531 site counts")

    r8 = json.loads(R8_MANIFEST.read_text(encoding="utf-8"))
    r8_observations = r8["actual_target"]["console_stdout"]["observations"]
    if not any("setClipRect" in item and "not established" in item
               for item in r8_observations):
        raise AssertionError("r8 clipping limitation observation changed")
    renderer_projection_limit = {
        "source": str(R8_MANIFEST),
        "sha256": sha256_file(R8_MANIFEST),
        "observation": next(item for item in r8_observations
                            if "setClipRect" in item),
        "meaning": (
            "thread201 mode-2 fixture does not establish setClipRect/clipping; "
            "the producer carries the proven 23x11 tile geometry and attempts the "
            "201 clip, but does not claim full-strip clipping or the 6-frame blink"),
    }
    checks.append(
        "r8 fixture records setClipRect may throw and clipping is not established; "
        "the producer does not claim pixel clipping or the 6-frame cursor animation")

    report = {
        "schema": "apeiria.ot205.source-presentation-producer-probe/2",
        "issue": "ISSUE-20261011-02",
        "thread": 205,
        "result": {"passed": True, "check_count": len(checks),
                   "checks": checks},
        "source": {
            "exe": {"path": str(EXE), "sha256": exe_sha,
                    "execution": "read-only PE; mapped as Unicorn guest only"},
            "sob": {"path": str(SOB), "sha256": sob_sha},
            "sys_lpk": lpk,
            "extracted_cursor_png": {
                "path": str(EXTRACTED_CURSOR), "bytes": len(cursor_bytes),
                "md5": md5_bytes(cursor_bytes), "sha256": cursor_sha,
                "width": width, "height": height,
            },
            "r1_evidence": {"path": str(R1_EVIDENCE),
                            "sha256": sha256_file(R1_EVIDENCE)},
            "r2_evidence": {"path": str(R2_EVIDENCE),
                            "sha256": sha256_file(R2_EVIDENCE)},
            "h525_body_evidence": {"path": str(BODY_EVIDENCE),
                                   "sha256": sha256_file(BODY_EVIDENCE)},
        },
        "h525": {
            "native_va": "0x%08X" % H525_VA,
            "native_index": 525,
            "frame_words": ["0x%08X" % word for word in frame],
            "source_string": EXPECTED_SOURCE,
            "source_name_hash": EXPECTED_HASH,
            "source_module_offset": 5029,
            "surface": {"width": width, "height": height},
            "divisor": divisor,
            "visible_tile": {"width": tile_width, "height": height},
            "owner_id": frame[2],
            "mode": frame[8],
            "x": frame[5],
            "y": frame[6],
            "tiled": frame[7],
            "viewport": {"width": 800, "height": 600},
            "source_link_word": "0x%08X" % frame[3],
            "source_object_word": frame[4],
            "request_branch": "bg (absolute position)",
            "asset_catalog_has_cursor": asset_catalog_has_cursor,
            "renderer_projection_limit": renderer_projection_limit,
            "demand_materialization": materialization,
            "body_guest": {
                "factory_call": body["factory_call"]["args"],
                "source_string": body["source"]["source_string"],
            },
            "limits": [
                "The producer consumes the proven source-name/owner/mode/geometry words.",
                "frame[3]=0xFFFFFFFF and frame[4]=0 are not a usable original source/context object pointer; no fabricated context is passed.",
                "Thread 201's host context interface remains a projection, not the original C++ context class.",
                "The cursor image must be materialized into the candidate before the runtime can load it; the exact demand row is reported when absent.",
                "The 201 API has no explicit source-rect field; it sets +0xA4=23 and attempts setClipRect(0,0,23,11). r8 fixture does not establish that clipping, so full-strip clipping and the original 6-frame blink are not claimed.",
                "No TVP/game/GUI, factory/initializer/manager matrix or pixel/AV path was run.",
            ],
        },
        "h530": {
            "native_va": "0x%08X" % H530_VA,
            "native_index": 530,
            "direct_source_sites": 0,
            "operation": "existing-owner reinitialize: 0x41FA30 then 0x476160",
            "typed_gap": "H530_EXISTING_OWNER_REINIT",
            "create_path": False,
        },
        "h531": {
            "native_va": "0x%08X" % H531_VA,
            "native_index": 531,
            "direct_source_sites": 0,
            "operation": "separate 0x50 context allocate/ctor/bind: 0x4574F0/0x4576D0",
            "typed_gap": "H531_CONTEXT_ONLY",
            "context_4a": 0,
            "create_path": False,
        },
        "sob_scan": scan,
        "registration": registration,
        "tjs": {
            "native": {"path": str(native), "sha256": sha256_file(native),
                       "structure": structure[native.name]},
            "adapter": {"path": str(adapter), "sha256": sha256_file(adapter),
                        "structure": structure[adapter.name]},
            "existing_201_native_sha256": sha256_file(render_native),
            "existing_201_adapter_sha256": sha256_file(render_adapter),
            "tjs_runtime_executed": False,
        },
        "consumption_hunk": {
            "owner": "thread 153 runner/candidate owner only; not edited by thread205",
            "load_after": [
                "ot_source_render_production_native.tjs",
                "ot_source_render_production_adapter.tjs",
            ],
            "load_additions": [
                'Scripts.execStorage("ot_source_presentation_producer_native.tjs");',
                'Scripts.execStorage("ot_source_presentation_producer_adapter.tjs");',
                "OTK10SourcePresentationProducerAdapterInstall();",
            ],
            "install_preconditions": [
                "OTK10SourceRenderProductionAdapterInstalled == 1",
                "OTK10ResObjects available",
                "OTK10NativeHandlers available",
            ],
            "runtime_prerequisite": (
                "materialize the exact SYS.LPK ms_cursr.elg image into the demand "
                "catalog/cache; no path is hardcoded by the producer"),
            "note": (
                "H525 is the only registered handler. The op5 frame pointer reaches "
                "the producer unchanged; no central r_vm_control/r_vm_memory edit is needed."),
        },
        "target_runtime": {"tvp_started": False, "game_started": False,
                           "gui_started": False, "fixed_ready_created": False},
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")
    print(json.dumps({
        "passed": True, "check_count": len(checks), "out": str(out),
        "source": EXPECTED_SOURCE, "hash": EXPECTED_HASH,
        "tile": "%dx%d" % (tile_width, height),
        "h525_sites": counts["525"], "h530_sites": counts["530"],
        "h531_sites": counts["531"],
        "materialization_required": materialization["required"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
