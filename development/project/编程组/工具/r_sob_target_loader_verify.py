#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""r_sob_target_loader_verify.py

Dual-architecture verification of the RSOB container reader / relocator target
implementations that this module may not modify:

    RSobContainerRead(rb, rd, sourceBase, sourceSize) -> descriptor
    RSobCopyRelocate(rd, wr, rb, wb, desc, destBase, funcBase, vectors) -> summary

What this tool proves
---------------------
The Python driver never feeds bytes through an API.  It reads the original
SOB0/SOB2 catalogue files locally, parses them with the independent mature
reference loader (lucifen_sob_loader.parse_container / relocate_buffer) and
materialises the expected relocated bodies.  A fresh game directory then gets

  * every canonical R/*.tjs definition (pure definitions, ASCII names only),
  * the candidate loader modules from --modules-dir,
  * r_sob_loader_fixture.tjs (this module's fixture),
  * the generated payload chunks (exact source bytes + exact expected bytes).

The genuine krkrZ Win32 and Win64 engines execute the fixture.  Inside the
engine the fixture drives the real RSobContainerRead / RSobCopyRelocate through
fixture owned bounded byte-array memory callbacks, compares every produced body
byte against the expected array, compares every source byte against the original
array and requires the 8-byte canaries in front of and behind the destination
body to survive untouched.  A matching relocation count alone never counts as a
pass.

Boundary rules
--------------
* --out must be a brand new directory below the workspace (the shared
  prepare_run_dir guard rejects existing / reparse-pointed / foreign paths).
* Original SOB bytes are only read locally, read-only, and are never sent to any
  API.  No original executable is launched.
* 60 s per target process, fixed by the reused base runner; a timeout is a
  failure and is never retried.
"""

import argparse
import hashlib
import importlib.util
import json
import shutil
import struct
import sys
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

U32 = 0xFFFFFFFF
EXIT_OK = 0
EXIT_FAIL = 1
EXIT_INPUT = 2

NEWLINE = chr(10)

PROJECT = "我们没有翅膀——格雷塔迦露德与柳木原"
PROGRAM_GROUP = ("工程", PROJECT, "编程组")
BASE_TOOL_REL = PROGRAM_GROUP + ("工具", "r_lpk_reader_verify.py")
REFERENCE_REL = PROGRAM_GROUP + ("工具", "lucifen_sob_loader.py")
R_LAYER_REL = PROGRAM_GROUP + ("原作忠实层", "R")
SOURCE_REL = ("工程", "我们没有翅膀R", "语料", "R版SCRIPT")
KRRKZ_REL = ("工具", "krkrz", "krkrz_20171225")
MODULES_REL = PROGRAM_GROUP + ("演出链路", "R_SOB容器装载证据_20261023", "fixtures")

FIXTURE_NAME = "r_sob_loader_fixture.tjs"
PAYLOAD_FMT = "r_sob_payload_%02d.tjs"
ENGINE_FMT = "tvpwin%d.exe"

# Reference facts of the original R catalogue.  They are preconditions on the
# input corpus, not a hardcoded green: the actual counts are recomputed from the
# files, recorded in the receipt and cross checked against these values.
EXPECTED_CONTAINERS = 22
EXPECTED_RELOCATIONS = 42690
EXPECTED_BODY_BYTES = 607129

PAYLOAD_BUDGET = 120000
SENTINEL = 0xCC
CANARY = 8
SRC_GAP = 0x1000
DST_GAP = 0x1000
GUEST_START = 0x10000000
GUEST_LIMIT = 0x70000000
VECTOR_BASE = 0x50000000
FUNC_BASE = 0x68000000

BASE = None


class InputError(Exception):
    """Bad invocation or missing precondition.  Exit code 2."""


class BoundaryError(InputError):
    """Write-boundary or guard violation.  Exit code 2."""


class VerificationError(Exception):
    """A conformance check failed.  Exit code 1."""


# ---------------------------------------------------------------------------
# small utilities
# ---------------------------------------------------------------------------

def log(message):
    print("[sob] %s" % message, file=sys.stderr, flush=True)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    digest = hashlib.sha256()
    with open(str(path), "rb") as handle:
        while True:
            block = handle.read(1 << 20)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def rel_posix(path, root):
    try:
        return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
    except Exception:
        return str(path)


def align_up(value, align):
    return (value + align - 1) // align * align


def write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path), "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def find_workspace():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "AGENTS.md").is_file() and (parent / "Galgame.md").is_file():
            return parent
    raise BoundaryError("workspace root (AGENTS.md + Galgame.md) not found above %s" % here)


def load_module(name, path):
    if not path.is_file():
        raise InputError("missing module: %s" % path)
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise InputError("cannot load module: %s" % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------
# reference container builder (synthetic negative cases only)
# ---------------------------------------------------------------------------

def build_sob_container(magic, code_bytes, body, maps):
    """Mirror of the on-disk SOB0/SOB2 layout used by the reference parser."""
    tables = bytearray()
    for index in range(6):
        entries = maps[index]
        tables += struct.pack("<I", len(entries))
        for site, value in entries:
            tables += struct.pack("<II", int(site) & U32, int(value) & U32)
    return (bytes(magic) + struct.pack("<I", len(tables)) + bytes(tables)
            + struct.pack("<II", int(code_bytes) & U32, len(body)) + bytes(body))


# ---------------------------------------------------------------------------
# case construction
# ---------------------------------------------------------------------------

def make_container_case(cid, name, data, reference, cursor, kind):
    """Build one container case from real or synthetic SOB bytes."""
    try:
        desc = reference.parse_container(data, name)
    except Exception as exc:
        raise InputError("reference loader rejected %s: %s" % (name, exc))
    header = int(desc["header"])
    code_bytes = int(desc["ss"])
    body_bytes = int(desc["se"])
    body = data[header:header + body_bytes]
    if len(body) != body_bytes:
        raise InputError("reference body length mismatch on %s" % name)

    src_off = SRC_GAP
    dst_off = src_off + len(data) + DST_GAP
    mem_size = dst_off + body_bytes + DST_GAP
    mem_base = cursor
    cursor = align_up(cursor + mem_size, 0x10000)
    if cursor > GUEST_LIMIT:
        raise InputError("guest memory layout exhausted at %s" % name)

    vectors = []
    for table_index in range(3):
        table = desc["maps"][table_index]
        span = (max(table.values()) + 1) if table else 0
        if span > 65536:
            raise InputError("vector %d needs %d entries in %s"
                             % (table_index, span, name))
        vectors.append([(VECTOR_BASE + table_index * 0x00100000 + i * 8) & U32
                        for i in range(span)])

    func_base = (FUNC_BASE + (cursor >> 16) * 0x1000) & U32
    dest_base = (mem_base + dst_off) & U32

    expected = b""
    trace = []
    if kind in ("container", "mutate"):
        try:
            relocated, trace = reference.relocate_buffer(
                body, desc["maps"], code_bytes, dest_base, func_base, vectors)
        except Exception as exc:
            raise InputError("reference relocation failed on %s: %s" % (name, exc))
        expected = bytes(relocated)

    maps_pairs = [[[int(site), int(value)] for site, value in table.items()]
                  for table in desc["maps"]]

    case = {
        "id": cid,
        "kind": kind,
        "memBase": mem_base,
        "memSize": mem_size,
        "srcOff": src_off,
        "dstOff": dst_off,
        "src": list(data),
        "exp": list(expected),
        "magic": struct.unpack("<I", data[:4])[0],
        "sourceSize": len(data),
        "header": header,
        "ss": code_bytes,
        "se": body_bytes,
        "maps": maps_pairs,
        "funcBase": func_base,
        "vectors": vectors,
        "relocCount": len(trace),
        "groupCounts": [len(desc["maps"][i]) for i in range(5)],
    }
    case["_meta"] = {
        "id": cid,
        "name": name,
        "kind": kind,
        "source_sha256": sha256_bytes(data),
        "source_bytes": len(data),
        "expected_sha256": sha256_bytes(expected) if expected else None,
        "code_bytes": code_bytes,
        "body_bytes": body_bytes,
        "relocations": len(trace),
        "vector_lengths": [len(v) for v in vectors],
        "source_base": (mem_base + src_off) & U32,
        "dest_base": dest_base,
    }
    return case, cursor


def make_reject_case(cid, name, data, cursor, note):
    src_off = SRC_GAP
    mem_size = src_off + len(data) + DST_GAP
    mem_base = cursor
    cursor = align_up(cursor + mem_size, 0x10000)
    if cursor > GUEST_LIMIT:
        raise InputError("guest memory layout exhausted at %s" % name)
    case = {
        "id": cid,
        "kind": "reject",
        "memBase": mem_base,
        "memSize": mem_size,
        "srcOff": src_off,
        "src": list(data),
        "sourceSize": len(data),
    }
    case["_meta"] = {
        "id": cid,
        "name": name,
        "kind": "reject",
        "source_sha256": sha256_bytes(data),
        "source_bytes": len(data),
        "note": note,
    }
    return case, cursor


def build_positive_cases(containers, reference):
    cases = []
    cursor = GUEST_START
    relocations = 0
    body_bytes = 0
    for index, item in enumerate(containers):
        case, cursor = make_container_case(
            "p%03d" % index, item["rel"], item["data"], reference, cursor, "container")
        relocations += int(case["relocCount"])
        body_bytes += int(case["se"])
        cases.append(case)
    return cases, cursor, relocations, body_bytes


def build_negative_cases(declarations, reference, cursor):
    cases = []

    if declarations:
        decl_data = declarations[0]["data"]
        decl_name = declarations[0]["rel"]
    else:
        decl_data = (b"SOB1" + struct.pack("<I", 4) + b"\x01\x02\x03\x04"
                     + struct.pack("<III", 0, 0, 0))
        decl_name = "synthetic/sob1_decl.sob"
    case, cursor = make_reject_case(
        "n000", decl_name, decl_data, cursor,
        "SOB1 variable declarations are not a code container and must be rejected")
    cases.append(case)

    body = bytes(range(32))
    good = build_sob_container(b"SOB0", 16, body,
                               [[(16, 0)], [], [], [(8, 0x40)], [(20, 0x80)], []])

    case, cursor = make_reject_case(
        "n001", "synthetic/truncated.sob", good[:-3], cursor,
        "truncated body (header + se != file length) must be rejected")
    cases.append(case)

    broken = bytearray(good)
    struct.pack_into("<I", broken, 4, struct.unpack_from("<I", broken, 4)[0] + 24)
    case, cursor = make_reject_case(
        "n002", "synthetic/table_outside_file.sob", bytes(broken), cursor,
        "malformed relocation table length must be rejected")
    cases.append(case)

    duplicate = build_sob_container(
        b"SOB0", 16, body,
        [[(16, 0)], [], [], [(8, 0x40), (8, 0x41)], [(20, 0x80)], []])
    case, cursor = make_reject_case(
        "n003", "synthetic/duplicate_site.sob", duplicate, cursor,
        "duplicate relocation site must be rejected")
    cases.append(case)

    table5 = build_sob_container(
        b"SOB0", 16, body,
        [[(16, 0)], [], [], [(8, 0x40)], [(20, 0x80)], [(24, 1)]])
    case, cursor = make_reject_case(
        "n004", "synthetic/table5_nonempty.sob", table5, cursor,
        "non empty relocation table 5 must be rejected")
    cases.append(case)

    unaligned_code = build_sob_container(
        b"SOB0", 16, body,
        [[(16, 0)], [], [], [(6, 0x40)], [(20, 0x80)], []])
    case, cursor = make_reject_case(
        "n005", "synthetic/code_site_unaligned.sob", unaligned_code, cursor,
        "unaligned relocation site inside the code block must be rejected")
    cases.append(case)

    unaligned_ss = build_sob_container(
        b"SOB0", 14, body,
        [[(16, 0)], [], [], [(8, 0x40)], [(20, 0x80)], []])
    case, cursor = make_reject_case(
        "n006", "synthetic/code_bytes_unaligned.sob", unaligned_ss, cursor,
        "code byte count that is not a multiple of four must be rejected")
    cases.append(case)

    vector_oob = build_sob_container(b"SOB0", 16, body,
                                     [[(16, 1)], [], [], [], [], []])
    case, cursor = make_container_case(
        "n007", "synthetic/vector_index_oob.sob", vector_oob, reference, cursor,
        "reloc_reject")
    case["vectors"] = [[0x0000A000], [], []]
    case["_meta"]["note"] = ("relocation vector index out of range must be rejected "
                              "before any destination write")
    cases.append(case)

    case, cursor = make_container_case(
        "n008", "synthetic/source_dest_overlap.sob", good, reference, cursor,
        "reloc_reject")
    # Place the destination four bytes before the serialized body so the
    # destination range really overlaps the source range.  A destination at the
    # body start would also overlap, but copying there is byte-idempotent; the
    # shifted range makes any write before the required rejection observable in
    # SOBCheckSource.  This is a negative fixture only: the production loader is
    # never weakened.
    overlap_base = (case["memBase"] + case["srcOff"] + case["header"] - 4) & U32
    source_lo = case["memBase"] + case["srcOff"]
    source_hi = source_lo + case["sourceSize"]
    dest_hi = overlap_base + case["se"]
    if overlap_base < case["memBase"] or dest_hi > case["memBase"] + case["memSize"]:
        raise InputError("n008 destination range is outside fixture memory")
    if not (source_lo <= overlap_base and dest_hi <= source_hi):
        raise InputError("n008 destination range must stay inside the source range")
    if not (overlap_base < source_hi and source_lo < dest_hi):
        raise InputError("n008 destination range does not overlap the source range")
    case["destBase"] = overlap_base
    case["overlap"] = 1
    case["_meta"]["dest_base"] = overlap_base
    case["_meta"]["overlap_range"] = [overlap_base, dest_hi]
    case["_meta"]["note"] = ("destination overlapping the source must be rejected and "
                              "the source left intact")
    cases.append(case)

    unaligned_data = build_sob_container(b"SOB0", 8, bytes(range(16)),
                                         [[], [], [], [], [(10, 0x20)], []])
    case, cursor = make_container_case(
        "n009", "synthetic/unaligned_data.sob", unaligned_data, reference, cursor,
        "container")
    case["_meta"]["note"] = "unaligned DATA relocation site is legitimate and must be accepted"
    cases.append(case)

    mutated = build_sob_container(b"SOB0", 8, bytes(range(16)),
                                  [[], [], [], [], [(10, 0x20)], []])
    case, cursor = make_container_case(
        "n010", "synthetic/mutated_destination.sob", mutated, reference, cursor, "mutate")
    case["mutateOff"] = 5
    case["_meta"]["note"] = "whole-body validator must detect a deliberately mutated dst byte"
    cases.append(case)

    return cases, cursor


# ---------------------------------------------------------------------------
# staging: canonical R definitions + candidate modules
# ---------------------------------------------------------------------------

def collect_stage(root, modules_dir, r_dir):
    if not modules_dir.is_dir():
        raise InputError("modules dir missing: %s" % rel_posix(modules_dir, root))
    names = {}
    if r_dir.is_dir():
        for path in sorted(r_dir.iterdir(), key=lambda q: q.name):
            if not path.is_file() or path.suffix.lower() != ".tjs":
                continue
            if not path.name.isascii():
                log("skip non ASCII R definition %s" % path.name)
                continue
            names[path.name] = path
    for path in sorted(modules_dir.iterdir(), key=lambda q: q.name):
        if not path.is_file() or path.suffix.lower() != ".tjs":
            continue
        if not path.name.isascii():
            raise InputError("module file name must be ASCII: %s" % path.name)
        names[path.name] = path
    if FIXTURE_NAME not in names:
        raise InputError("fixture %s not found in %s"
                         % (FIXTURE_NAME, rel_posix(modules_dir, root)))
    order = [name for name in sorted(names) if name != FIXTURE_NAME]
    order.append(FIXTURE_NAME)
    return [names[name] for name in order], order


def scan_catalog(root, source_dir):
    if not source_dir.is_dir():
        raise InputError("source dir missing: %s" % rel_posix(source_dir, root))
    entries = []
    for path in sorted(source_dir.rglob("*"), key=lambda q: q.as_posix()):
        if not path.is_file() or path.suffix.lower() != ".sob":
            continue
        try:
            rel = path.relative_to(root).as_posix()
        except Exception:
            raise BoundaryError("catalogue file outside the workspace: %s" % path)
        data = path.read_bytes()
        entries.append({"rel": rel, "data": data, "sha256": sha256_bytes(data)})
    if not entries:
        raise InputError("no *.sob file below %s" % rel_posix(source_dir, root))
    return entries


# ---------------------------------------------------------------------------
# payload emission
# ---------------------------------------------------------------------------

def split_chunks(cases, budget):
    chunks = []
    current = []
    weight = 0
    for case in cases:
        size = len(case.get("src", [])) + len(case.get("exp", []))
        for table in case.get("maps", []):
            size += 2 * len(table)
        if current and weight + size > budget:
            chunks.append(current)
            current = []
            weight = 0
        current.append(case)
        weight += size
    if current:
        chunks.append(current)
    return chunks


def render_payloads(cases):
    plain = []
    for case in cases:
        plain.append(dict((k, v) for k, v in case.items() if not k.startswith("_")))
    rendered = []
    for index, chunk in enumerate(split_chunks(plain, PAYLOAD_BUDGET)):
        text = ("global.SOBPayloadChunks.add(" + BASE.tjs(chunk) + ");" + NEWLINE)
        rendered.append((PAYLOAD_FMT % index, text))
    return rendered


def startup_text(load_order, payload_names, nonce):
    lines = []
    lines.append("Debug.startLogToFile();")
    lines.append("try {")
    lines.append("  global.C0Nonce = \"%s\";" % nonce)
    for name in load_order:
        lines.append("  Scripts.execStorage('%s');" % name)
    lines.append("  global.SOBPayloadChunks = [];")
    for name in payload_names:
        lines.append("  Scripts.execStorage('%s');" % name)
    lines.append("  RSobFixtureMain();")
    lines.append("} catch(e) {")
    lines.append("  Debug.message('C0_FAIL ' + global.C0Nonce + ' ' + "
                 "((typeof e == 'Object') ? e.message : ('' + e)));")
    lines.append("}")
    lines.append("System.exit();")
    return NEWLINE.join(lines) + NEWLINE


# ---------------------------------------------------------------------------
# console parsing
# ---------------------------------------------------------------------------

def strip_timestamp(line):
    if (len(line) >= 9 and line[0:2].isdigit() and line[2] == ":"
            and line[3:5].isdigit() and line[5] == ":" and line[6:8].isdigit()
            and line[8] == " "):
        return line[9:]
    return line


def parse_info(text, nonce):
    prefix = "C0_INFO " + nonce + " "
    rows = []
    for raw in text.replace("\x00", "").splitlines():
        line = strip_timestamp(raw.strip())
        if not line.startswith(prefix):
            continue
        parts = line.split()
        if len(parts) < 4:
            continue
        row = {"id": parts[2]}
        for token in parts[3:]:
            if "=" in token:
                key, value = token.split("=", 1)
                try:
                    row[key] = int(value)
                except ValueError:
                    pass
        rows.append(row)
    return rows


def read_console(arch_dir):
    path = Path(arch_dir) / "evidence" / "console.utf8.txt"
    if path.is_file():
        return path.read_text(encoding="utf-8", errors="replace")
    return ""


# ---------------------------------------------------------------------------
# job execution
# ---------------------------------------------------------------------------

def make_job(key, cases):
    info_bytes = 0
    info_relocs = 0
    for case in cases:
        if case["kind"] in ("container", "mutate"):
            info_bytes += int(case["se"])
            info_relocs += int(case["relocCount"])
    return {
        "key": key,
        "kind": key,
        "cases": cases,
        "expected_cases": len(cases),
        "info_bytes": info_bytes,
        "info_relocs": info_relocs,
    }


def build_job(context, job):
    root = context["root"]
    run_dir = context["run_dir"]
    job_dir = run_dir / "jobs" / job["key"]
    job_dir.mkdir(parents=True, exist_ok=True)
    verdict = {
        "key": job["key"],
        "kind": job["kind"],
        "expected_cases": job["expected_cases"],
        "expected_info_bytes": job["info_bytes"],
        "expected_info_relocs": job["info_relocs"],
        "arches": {},
        "passed": False,
    }
    try:
        payloads = render_payloads(job["cases"])
        payload_names = [name for name, _ in payloads]
        for arch, engine in (("32", context["engine32"]), ("64", context["engine64"])):
            arch_dir = job_dir / ("engine" + arch)
            game = arch_dir / "game"
            savedata = arch_dir / "savedata"
            game.mkdir(parents=True, exist_ok=True)
            savedata.mkdir(parents=True, exist_ok=True)
            for src in context["stage"]:
                shutil.copyfile(str(src), str(game / src.name))
            for name, text in payloads:
                write_text(game / name, text)
            nonce = uuid.uuid4().hex
            write_text(game / "startup.tjs",
                       startup_text(context["load_order"], payload_names, nonce))
            outcome = BASE.run_engine(engine, game, savedata, nonce, arch_dir,
                                      job["expected_cases"])
            info = parse_info(read_console(arch_dir), nonce)
            info_bytes = sum(int(row.get("bytes", 0)) for row in info)
            info_relocs = sum(int(row.get("relocs", 0)) for row in info)
            info_ok = (info_bytes == job["info_bytes"]
                       and info_relocs == job["info_relocs"]
                       and len(info) == sum(1 for c in job["cases"]
                                            if c["kind"] in ("container", "mutate")))
            outcome["engine"] = rel_posix(engine, root)
            outcome["engine_sha256"] = sha256_file(engine)
            outcome["info"] = {
                "bytes": info_bytes,
                "relocs": info_relocs,
                "expected_bytes": job["info_bytes"],
                "expected_relocs": job["info_relocs"],
                "ok": info_ok,
            }
            outcome["ok"] = bool(outcome.get("ok")) and info_ok
            verdict["arches"][arch] = outcome
        verdict["passed"] = (len(verdict["arches"]) == 2
                             and all(item.get("ok") for item in verdict["arches"].values()))
    except Exception as exc:
        verdict["error"] = "%s: %s" % (type(exc).__name__, exc)
        verdict["traceback"] = traceback.format_exc()[-4000:]
        verdict["passed"] = False
    write_text(run_dir / "evidence" / (job["key"] + ".verdict.json"),
               json.dumps(verdict, ensure_ascii=False, indent=2))
    return verdict


# ---------------------------------------------------------------------------
# command line
# ---------------------------------------------------------------------------

def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="r_sob_target_loader_verify.py",
        description="RSOB container reader/relocator target verification on real "
                    "krkrZ Win32/Win64")
    parser.add_argument("--out", required=True,
                        help="fresh output directory below 临时/ or 子代理工作区/")
    parser.add_argument("--modules-dir", default=None,
                        help="candidate loader module directory (default assembled/target-sob-loader)")
    parser.add_argument("--source-dir", default=None,
                        help="original R SCRIPT catalogue directory")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--engine32", default=None)
    parser.add_argument("--engine64", default=None)
    parser.add_argument("--expect-containers", type=int, default=EXPECTED_CONTAINERS)
    parser.add_argument("--expect-relocations", type=int, default=EXPECTED_RELOCATIONS)
    parser.add_argument("--expect-body-bytes", type=int, default=EXPECTED_BODY_BYTES)
    return parser.parse_args(argv)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main(argv=None):
    global BASE
    args = parse_args(sys.argv[1:] if argv is None else argv)
    summary = {
        "schema": "r_sob_target_loader_verify/1",
        "issue": "ISSUE-20261011-02-original-fidelity",
        "scope": "RSOB container read + relocation on real krkrZ Win32/Win64",
        "passed": False,
        "failures": [],
        "notes": [
            "container loader link foundation only: no source/host game performance "
            "or full fidelity claim is made by this tool",
        ],
    }
    run_dir = None
    try:
        if args.jobs <= 0:
            raise InputError("--jobs must be a positive integer")
        root = find_workspace()
        BASE = load_module("_r_sob_base_harness", root.joinpath(*BASE_TOOL_REL))
        try:
            guard_root, guard = BASE.resolve_workspace()
        except BASE.InputError as exc:
            raise BoundaryError(str(exc))
        if Path(guard_root).resolve() != root:
            raise BoundaryError("workspace guard mismatch: %s vs %s" % (guard_root, root))
        try:
            run_dir = BASE.prepare_run_dir(root, guard, args.out)
        except BASE.InputError as exc:
            raise BoundaryError(str(exc))
        summary["run_dir"] = rel_posix(run_dir, root)
        summary["tool_sha256"] = sha256_file(Path(__file__).resolve())

        BASE.bootstrap_paths(root)
        try:
            import performance_runtime  # noqa: F401
        except Exception as exc:
            raise InputError("performance_runtime unavailable: %s: %s"
                             % (type(exc).__name__, exc))

        reference = load_module("_r_sob_reference_loader", root.joinpath(*REFERENCE_REL))
        summary["reference_loader_sha256"] = sha256_file(root.joinpath(*REFERENCE_REL))

        modules_dir = (Path(args.modules_dir) if args.modules_dir
                       else root.joinpath(*MODULES_REL))
        source_dir = (Path(args.source_dir) if args.source_dir
                      else root.joinpath(*SOURCE_REL))
        r_dir = root.joinpath(*R_LAYER_REL)
        engine32 = (Path(args.engine32) if args.engine32
                    else root.joinpath(*KRRKZ_REL) / (ENGINE_FMT % 32))
        engine64 = (Path(args.engine64) if args.engine64
                    else root.joinpath(*KRRKZ_REL) / (ENGINE_FMT % 64))
        for path in (engine32, engine64):
            if not path.is_file():
                raise InputError("missing engine: %s" % rel_posix(path, root))

        stage, load_order = collect_stage(root, modules_dir, r_dir)
        summary["modules"] = [
            {"name": path.name,
             "source": rel_posix(path, root),
             "source_sha256": sha256_file(path)}
            for path in stage]

        catalog = scan_catalog(root, source_dir)
        containers = []
        declarations = []
        others = []
        for item in catalog:
            magic = item["data"][:4]
            if magic == b"SOB1":
                declarations.append(item)
            elif magic in (b"SOB0", b"SOB2"):
                containers.append(item)
            else:
                others.append(item)
        summary["catalog"] = [
            {"name": item["rel"],
             "bytes": len(item["data"]),
             "sha256": item["sha256"],
             "magic": item["data"][:4].decode("latin-1")}
            for item in catalog]
        if not containers:
            raise InputError("no SOB0/SOB2 container in the catalogue")

        positive, cursor, total_relocs, total_body = build_positive_cases(containers, reference)
        negative, cursor = build_negative_cases(declarations, reference, cursor)

        summary["catalog_totals"] = {
            "containers": len(containers),
            "declarations": len(declarations),
            "other": len(others),
            "relocations": total_relocs,
            "body_bytes": total_body,
        }
        if args.expect_containers and len(containers) != args.expect_containers:
            raise InputError("catalogue container count %d != %d"
                             % (len(containers), args.expect_containers))
        if args.expect_relocations and total_relocs != args.expect_relocations:
            raise InputError("catalogue relocation count %d != %d"
                             % (total_relocs, args.expect_relocations))
        if args.expect_body_bytes and total_body != args.expect_body_bytes:
            raise InputError("catalogue body byte count %d != %d"
                             % (total_body, args.expect_body_bytes))

        summary["cases"] = ([case["_meta"] for case in positive]
                            + [case["_meta"] for case in negative])

        jobs = [make_job("positive", positive), make_job("negative", negative)]
        context = {
            "root": root,
            "run_dir": run_dir,
            "stage": stage,
            "load_order": load_order,
            "engine32": engine32,
            "engine64": engine64,
        }
        log("running %d job(s) x 2 arches (%d positive / %d negative cases)"
            % (len(jobs), len(positive), len(negative)))
        verdicts = []
        with ThreadPoolExecutor(max_workers=min(args.jobs, len(jobs))) as pool:
            futures = [pool.submit(build_job, context, job) for job in jobs]
            for job, future in zip(jobs, futures):
                try:
                    verdicts.append(future.result())
                except Exception as exc:
                    verdicts.append({"key": job["key"], "passed": False,
                                     "error": "%s: %s" % (type(exc).__name__, exc)})
        verdicts.sort(key=lambda item: item.get("key", ""))

        failures = []
        expected_by_key = dict((job["key"], job["expected_cases"]) for job in jobs)
        arch_cases = {"32": 0, "64": 0}
        arch_passed_cases = {"32": 0, "64": 0}
        for verdict in verdicts:
            key = verdict.get("key")
            if key not in expected_by_key:
                failures.append({"key": key, "error": "unexpected job"})
                continue
            for arch, item in verdict.get("arches", {}).items():
                judged = item.get("judged") or {}
                arch_cases[arch] += int(judged.get("cases", 0))
                arch_passed_cases[arch] += int(judged.get("passed", 0))
            if not verdict.get("passed"):
                failures.append({
                    "key": key,
                    "error": verdict.get("error"),
                    "arches": dict((arch, {"ok": item.get("ok"),
                                           "judged": item.get("judged"),
                                           "info": item.get("info")})
                                   for arch, item in verdict.get("arches", {}).items()),
                })
        seen = set(verdict.get("key") for verdict in verdicts)
        for key in expected_by_key:
            if key not in seen:
                failures.append({"key": key, "error": "missing job"})
        expected_total = len(positive) + len(negative)
        for arch in ("32", "64"):
            if arch_cases[arch] != expected_total:
                failures.append({"key": "arch-%s" % arch,
                                 "error": "judged case total %d != %d"
                                          % (arch_cases[arch], expected_total)})

        summary["jobs"] = []
        for verdict in verdicts:
            entry = {
                "key": verdict.get("key"),
                "passed": bool(verdict.get("passed")),
                "expected_cases": expected_by_key.get(verdict.get("key")),
                "arches": {},
            }
            for arch, item in verdict.get("arches", {}).items():
                entry["arches"][arch] = {
                    "ok": item.get("ok"),
                    "fresh": item.get("fresh"),
                    "nonce": item.get("nonce"),
                    "start_ns": item.get("start_ns"),
                    "console_sha256": item.get("console_sha256"),
                    "engine": item.get("engine"),
                    "engine_sha256": item.get("engine_sha256"),
                    "process": item.get("process"),
                    "judged": item.get("judged"),
                    "info": item.get("info"),
                }
            if verdict.get("error"):
                entry["error"] = verdict["error"]
            summary["jobs"].append(entry)
        summary["arch_case_totals"] = arch_cases
        summary["arch_passed_cases"] = arch_passed_cases
        summary["arch_case_expected"] = {"32": expected_total, "64": expected_total}
        summary["failures"] = failures
        summary["passed"] = bool(not failures and len(verdicts) == len(jobs))
        summary["finished_unix"] = int(time.time())
        write_text(run_dir / "receipt.json", json.dumps(summary, ensure_ascii=False, indent=2))
        if summary["passed"]:
            log("PASS: %d container cases + %d negative cases on both architectures"
                % (len(positive), len(negative)))
            return EXIT_OK
        log("FAIL: see receipt.json")
        return EXIT_FAIL
    except BoundaryError as exc:
        summary["failures"].append({"kind": "boundary", "detail": str(exc)})
        log("BOUNDARY-ERROR: %s" % exc)
        return _finish(run_dir, summary, EXIT_INPUT)
    except InputError as exc:
        summary["failures"].append({"kind": "input", "detail": str(exc)})
        log("INPUT-ERROR: %s" % exc)
        return _finish(run_dir, summary, EXIT_INPUT)
    except VerificationError as exc:
        summary["failures"].append({"kind": "verification", "detail": str(exc)})
        log("VERIFICATION-ERROR: %s" % exc)
        return _finish(run_dir, summary, EXIT_FAIL)
    except Exception as exc:
        summary["failures"].append({"kind": "internal",
                                    "detail": "%s: %s" % (type(exc).__name__, exc),
                                    "traceback": traceback.format_exc()[-4000:]})
        log("INTERNAL-ERROR: %s" % exc)
        return _finish(run_dir, summary, EXIT_FAIL)


def _finish(run_dir, summary, code):
    summary["finished_unix"] = int(time.time())
    summary["passed"] = False
    if run_dir is not None:
        write_text(Path(run_dir) / "receipt.json",
                   json.dumps(summary, ensure_ascii=False, indent=2))
    print(json.dumps({"passed": False, "failures": summary["failures"]},
                     ensure_ascii=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
