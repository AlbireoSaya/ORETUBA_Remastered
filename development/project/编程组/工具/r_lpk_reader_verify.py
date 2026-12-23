#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""r_lpk_reader_verify.py — ISSUE-20261011-02 C module (RLPKRead / 0x491430)
verification harness.

What this tool proves
---------------------
ordered mode
    A small synthetic matrix is executed on the original x86 reader 0x491430 by
    Unicorn with *every* callee replaced by a controlled numeric stub that
    follows an explicit per-case plan.  The oracle captures, in order:
      * business BYTE/DWORD memory reads and writes (frame business locals
        frame-0x14/-0x10/-0xc/-0x8/-0x4 and the parameter window
        frame+0x8..frame+0x18, the output/header/heap buffers), taken only from
        the reader body, with the x86 ABI stack bookkeeping (push/pop/call/
        leave/__chkstk) explicitly excluded,
      * one record per controlled callee invocation carrying its arguments and
        its result,
      * the final contents (32-bit FNV-ish digest) of the output / header /
        heap buffers.
    The TJS target replays exactly the same plan through the production SDK and
    compares its own read/write/call stream event by event, so a matching return
    code alone never counts as a pass.

integration mode
    All 446 SCRIPT.LPK entries are replayed by the target through the real
    SeekEntry / Decode / Restore / RLPKRead SDK entry points using the original
    stored bytes; the produced plain bytes must equal the bytes produced by the
    original x86 reader 0x491430 running with real callees and the existing
    HostMemory / ReadOnlyFiles host bridges.

Boundary rules
--------------
* Every artefact is written below --run-dir, which must be a fresh directory
  inside the workspace below 临时/ or 子代理工作区/ and must not already exist.
* No ancestor may be a reparse point.
* The original install medium is opened read-only.  ORETUBAR.EXE is never
  launched by the operating system and no DLL is loaded from it; only Unicorn
  executes its bytes.
* 60 s per target process, fixed; a timeout is a failure and is never retried.
"""

import argparse
import concurrent.futures
import hashlib
import importlib.util
import json
import os
import shutil
import struct
import sys
import threading
import time
import traceback
import uuid
from pathlib import Path

# ---------------------------------------------------------------------------
# constants
# ---------------------------------------------------------------------------

ORETUBAR_SHA256 = "b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33"
U32 = 0xFFFFFFFF
EXIT_OK = 0
EXIT_FAIL = 1
EXIT_INPUT = 2
EXECUTE_TIMEOUT = 60

PROJECT = "我们没有翅膀——格雷塔迦露德与柳木原"
PROGRAM_GROUP = ("工程", PROJECT, "编程组")
TOOL_REL = PROGRAM_GROUP + ("工具", "r_lpk_reader_verify.py")
FIXTURE_REL = ("工程", "我们没有翅膀——格雷塔迦露德与柳木原", "编程组", "演出链路",
               "R_TJSLPK解码与完整读取证据_20261018", "fixtures", "r_lpk_reader_fixture.tjs")
SDK_FILES = ("r_lpk_reader.tjs", "r_lpk_codec.tjs", "r_lpk_record.tjs")
SDK_REL = PROGRAM_GROUP + ("原作忠实层", "R")
SETUP_REL = ("备份", "我们没有翅膀R-安装介质", "SET_UP")
SOURCE_REL = ("工程", "我们没有翅膀R", "语料", "R版SCRIPT")
KRRKZ_REL = ("工具", "krkrz", "krkrz_20171225")
ENGINE_FMT = "tvpwin%d.exe"
SCRIPT_LPK_NAME = "SCRIPT.LPK"

EXPECTED_ENTRIES = 446
REPARSE_POINT = 0x400

# ---- original x86 reader and controlled-callee stubs ----------------------
READER_ENTRY = 0x00491430
READER_BODY_LO = 0x00491430
READER_BODY_HI = 0x00491650
META_ENTRY = 0x004912A0          # RLPKSeekEntry
DECODE_ENTRY = 0x004B0C80        # RLPKDecode
MALLOC_ENTRY = 0x0050577F        # operator new / malloc
FREE_ENTRY = 0x0044B6B0          # operator delete / free
READFILE_IAT = 0x00518248
SETFILE_IAT = 0x00518244
READER_BUDGET = 400000

ALLOC_STUB = 0x0200E300
PROG_STUB = 0x0200E320
READ_STUB = 0x0200E340

# ---- synthetic guest layout used by the ordered matrix --------------------
SPLIT_BASE = 0x02F00000
SPLIT_SPAN = 0x00200000
FRAME_PREF = 0x03000800
OBJ = 0x03001000
OUT = 0x03002000
HDR = 0x03003000
HEAP = 0x03004000
OUT_SPAN = 0x200
HDR_SPAN = 0x100
HEAP_SPAN = 0x100
FRAME_WIN = 0x20
ZERO_LO = 0x02FF0000
ZERO_HI = 0x03008000
STUB_PAGE_LO = 0x0200E300
STUB_PAGE_HI = 0x0200E400
ESP0 = FRAME_PREF + 0x1C
INDEX_ADDR = 0x05000000                # integration index table

# ---- integration guest layout (fixture side) ------------------------------
OUT_BASE = 0x09000000
OUT_BLOCK_SPAN = 0x4000

PRINT_LOCK = threading.Lock()


# ---------------------------------------------------------------------------
# errors
# ---------------------------------------------------------------------------

class InputError(Exception):
    """Bad invocation or missing precondition.  Exit code 2."""


class BoundaryError(InputError):
    """Write-boundary violation.  Exit code 2."""


class VerificationError(Exception):
    """A conformance check failed.  Exit code 1."""


# ---------------------------------------------------------------------------
# small utilities
# ---------------------------------------------------------------------------

def log(message):
    with PRINT_LOCK:
        print(message, file=sys.stderr, flush=True)


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            block = handle.read(1 << 20)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def fnv_digest(data):
    """Must stay identical to the fixture C0Hash helper."""
    h = 0x811C9DC5
    for byte in data:
        h = (h + byte) & U32
        h = (h * 31) & U32
    return h


def rel_posix(path, root):
    try:
        return Path(path).resolve().relative_to(root).as_posix()
    except Exception:
        return str(path)


def is_inside(child, parent):
    try:
        return child == parent or child.is_relative_to(parent)
    except AttributeError:  # pragma: no cover
        c = Path(child).resolve().parts
        p = Path(parent).resolve().parts
        return c[:len(p)] == p


def is_reparse_point(path):
    try:
        info = os.lstat(path)
    except OSError:
        return False
    if getattr(info, "st_file_attributes", 0) & REPARSE_POINT:
        return True
    try:
        return Path(path).is_symlink()
    except OSError:
        return False


def close_quietly(obj):
    if obj is None:
        return
    try:
        obj.close()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# workspace discovery and write boundary
# ---------------------------------------------------------------------------

def find_workspace():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "AGENTS.md").is_file() and (parent / "Galgame.md").is_file():
            return parent
    raise BoundaryError("workspace root (AGENTS.md + Galgame.md) not found above %s" % here)


def bridge_workspace_path(root):
    """Load the existing workspace_path guard and validate the workspace root.

    The helper takes a raw value and must be called *without* directory=True so
    that a target directory which does not exist yet can still be validated.
    """
    bridge = root / ".codex" / "agents" / "run-editor-easy.py"
    if not bridge.is_file():
        raise InputError("workspace_path bridge not found: %s" % bridge)
    try:
        spec = importlib.util.spec_from_file_location("_r_lpk_reader_bridge", bridge)
        if spec is None or spec.loader is None:
            raise InputError("cannot load workspace_path bridge: %s" % bridge)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except InputError:
        raise
    except Exception as exc:
        raise InputError("workspace_path bridge failed to load: %s: %s"
                         % (type(exc).__name__, exc))
    fn = getattr(module, "workspace_path", None)
    if not callable(fn):
        raise InputError("workspace_path helper is unavailable in %s" % bridge)
    return fn


def resolve_workspace():
    root = find_workspace()
    fn = bridge_workspace_path(root)
    try:
        value = fn(root)
    except Exception as exc:
        raise BoundaryError("workspace_path rejected the workspace root: %s: %s"
                            % (type(exc).__name__, exc))
    if Path(value).resolve() != root:
        raise BoundaryError("workspace_path guard mismatch: %s vs %s" % (value, root))
    return root, fn


def reject_reparse_ancestors(root, target):
    if not is_inside(target, root):
        raise BoundaryError("path escapes workspace: %s" % target)
    if os.path.splitdrive(str(root))[0].lower() != os.path.splitdrive(str(target))[0].lower():
        raise BoundaryError("cross-drive path rejected: %s" % target)
    if is_reparse_point(root):
        raise BoundaryError("workspace root is a reparse point: %s" % root)
    cursor = root
    for part in target.relative_to(root).parts:
        cursor = cursor / part
        if cursor.exists() and is_reparse_point(cursor):
            raise BoundaryError("reparse-point ancestor rejected: %s" % cursor)


def prepare_run_dir(root, guard, raw):
    """Validate a brand-new run directory through the shared guard helper.

    workspace_path(raw) is deliberately called on the raw value so that the
    guard sees the new target itself rather than a directory that already
    exists (directory=True would require existence).
    """
    try:
        guarded = guard(raw)
    except Exception as exc:
        raise BoundaryError("workspace_path rejected --run-dir: %s: %s"
                            % (type(exc).__name__, exc))
    target = Path(guarded)
    if not target.is_absolute():
        target = root / target
    literal = Path(os.path.abspath(str(target)))
    reject_reparse_ancestors(root, literal)
    resolved = literal.resolve()
    reject_reparse_ancestors(root, resolved)
    rel = resolved.relative_to(root)
    top = rel.parts[0] if rel.parts else ""
    if top not in ("临时", "子代理工作区"):
        raise BoundaryError("--run-dir must live under 临时/ or 子代理工作区/ (got %s)"
                            % rel.as_posix())
    if resolved.exists():
        raise BoundaryError("--run-dir already exists, refusing to reuse: %s" % resolved)
    resolved.mkdir(parents=True)
    for name in ("jobs", "evidence", "native", "sidecars"):
        (resolved / name).mkdir(parents=True, exist_ok=True)
    return resolved


def bootstrap_paths(root):
    g = root / "工程" / PROJECT / "编程组"
    for candidate in (g / "逆向引擎",
                      g / "工具",
                      root / "工具" / "unicorn-2.1.4-py314",
                      root / "工程" / "我们没有翅膀R" / "工具"):
        if candidate.is_dir():
            text = str(candidate)
            if text not in sys.path:
                sys.path.append(text)


# ---------------------------------------------------------------------------
# LPK index reading (reuses lpk_media / X.decrypt_table / X.traverse_index)
# ---------------------------------------------------------------------------

def read_script_index(root, script_lpk):
    import lpk_media as M
    raw = Path(script_lpk).read_bytes() if False else None  # never hash the whole archive
    lp = M.load(str(script_lpk))
    try:
        mm = lp["mm"]
        k1 = int(lp["k1"]) & U32
        k2 = int(lp["k2"]) & U32
        header = bytes(mm[0:8])
        index_size = (struct.unpack_from("<I", mm, 4)[0] ^ k2) & 0xFFFFFF
        encrypted = bytes(mm[8:8 + index_size])
        table = bytearray(encrypted)
        M.X.decrypt_table(table, k2, M.X.ROTATE_PATTERN)
        table = bytes(table)
        plen = table[4]
        trie_start = 10 + plen
        trie_bytes = struct.unpack_from("<I", table, 6 + plen)[0]
        entry_start = trie_start + trie_bytes
        listed = list(M.X.traverse_index(table, trie_start, 2, entry_start, 13))
        ents = lp["ents"]
        entries = []
        for offset, name in listed:
            idx = (int(offset) - entry_start) // 13
            e = ents[name.lower()]
            stored_size = int(e["sc"])
            decoded_size = int(e["so"] or e["sc"])
            file_off = int(e["off"])
            stored = bytes(mm[file_off:file_off + stored_size])
            entries.append({
                "name": name,
                "index": idx,
                "stored_size": stored_size,
                "decoded_size": decoded_size,
                "compressed": bool(e["so"]),
                "stored_offset": file_off,
                "stored": stored,
            })
        meta = {
            "k1": k1,
            "k2": k2,
            "file_size": os.path.getsize(str(script_lpk)),
            "header_hex": header.hex(),
            "index_offset": 8,
            "index_size": index_size,
            "encrypted_index_sha256": sha256_bytes(encrypted),
            "decrypted_table_sha256": sha256_bytes(table),
            "trie_start": trie_start,
            "entry_start": entry_start,
            "index_bytes": list(table),
            "entry_count": len(entries),
        }
    finally:
        close_quietly(lp.get("mm"))
        close_quietly(lp.get("f"))
    if len(entries) != EXPECTED_ENTRIES:
        raise VerificationError("SCRIPT entry count %d != %d"
                                % (len(entries), EXPECTED_ENTRIES))
    return meta, entries


# ---------------------------------------------------------------------------
# ordered oracle: original x86 reader 0x491430 with controlled stubs
# ---------------------------------------------------------------------------

_ABI_SIMPLE = frozenset((0x68, 0x6A, 0x9C, 0x9D, 0xC9, 0xC2, 0xC3, 0xCA, 0xCB, 0xE8))


class OrderedOracle(object):
    """Runs 0x491430 with all callees stubbed and records the ordered IO."""

    def __init__(self, exe_path):
        import pe_min
        import lucifen_vm_micro
        import lucifen_thiscall_probe
        import unicorn
        from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
        from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBP, UC_X86_REG_EIP, UC_X86_REG_ESP

        self.unicorn = unicorn
        self.UC_HOOK_CODE = UC_HOOK_CODE
        self.UC_HOOK_MEM_READ = UC_HOOK_MEM_READ
        self.UC_HOOK_MEM_WRITE = UC_HOOK_MEM_WRITE
        self.EAX = UC_X86_REG_EAX
        self.EBP = UC_X86_REG_EBP
        self.EIP = UC_X86_REG_EIP
        self.ESP = UC_X86_REG_ESP

        self.pe = pe_min.PE(str(exe_path))
        self.uc = lucifen_vm_micro.map_pe(self.pe)
        self.probe = lucifen_thiscall_probe
        self.image_source = bytes(self.uc.mem_read(self.pe.image_base, self.pe.size_image))
        self.uc.mem_map(0, 0x1000)
        self.uc.mem_map(0x1FE0000, 0x20000)
        self.uc.mem_map(SPLIT_BASE, SPLIT_SPAN)
        self.uc.mem_write(0, b"\xff" * 4)

        self.frame = (ESP0 - 4) & U32
        self.capture_count = 0
        self.recording = False
        self.events = []
        self.rec_lo = []
        self.rec_hi = []
        self.current_plan = None
        self.plan_index = {}
        self.current_stored = b""
        self.saved_bytes = {}
        self.hooks = []
        self._install()

    # -- patching ----------------------------------------------------------
    def _patch(self, address, data):
        original = bytes(self.uc.mem_read(address, len(data)))
        self.saved_bytes.setdefault(address, original)
        self.uc.mem_write(address, data)
        try:
            self.uc.ctl_remove_cache(address, address + len(data))
        except Exception:
            pass

    def _install(self):
        self._patch(META_ENTRY, b"\xc2\x14\x00")     # ret 0x14 (5 args)
        self._patch(DECODE_ENTRY, b"\xc2\x10\x00")   # ret 0x10 (4 args)
        self._patch(MALLOC_ENTRY, b"\xc3")           # cdecl
        self._patch(FREE_ENTRY, b"\xc3")             # cdecl
        self._patch(ALLOC_STUB, b"\xc2\x0c\x00")     # ret 0x0c (3 args)
        self._patch(PROG_STUB, b"\xc2\x0c\x00")      # ret 0x0c (3 args)
        self._patch(READ_STUB, b"\xc2\x14\x00")      # ret 0x14 (5 args, stdcall)
        self.saved_bytes.setdefault(READFILE_IAT, bytes(self.uc.mem_read(READFILE_IAT, 4)))
        self.uc.mem_write(READFILE_IAT, struct.pack("<I", READ_STUB))
        self.saved_bytes.setdefault(SETFILE_IAT, bytes(self.uc.mem_read(SETFILE_IAT, 4)))
        self.uc.mem_write(SETFILE_IAT, struct.pack("<I", PROG_STUB))

        dispatch = {
            META_ENTRY: self._stub_metadata,
            DECODE_ENTRY: self._stub_decode,
            MALLOC_ENTRY: self._stub_malloc,
            FREE_ENTRY: self._stub_free,
            ALLOC_STUB: self._stub_alloc,
            PROG_STUB: self._stub_progress,
            READ_STUB: self._stub_readfile,
        }
        self.dispatch = dispatch
        for address in dispatch:
            self.hooks.append(self.uc.hook_add(self.UC_HOOK_CODE, self._on_code,
                                               begin=address, end=address))
        self.hooks.append(self.uc.hook_add(self.UC_HOOK_CODE, self._on_reader, begin=0x491445,
                                           end=0x491445))
        self.hooks.append(self.uc.hook_add(self.UC_HOOK_MEM_READ, self._on_read))
        self.hooks.append(self.uc.hook_add(self.UC_HOOK_MEM_WRITE, self._on_write))

    def close(self):
        for address, data in self.saved_bytes.items():
            self.uc.mem_write(address, data)
        for handle in self.hooks:
            try:
                self.uc.hook_del(handle)
            except Exception:
                pass
        self.hooks = []

    # -- capture -----------------------------------------------------------
    def _on_reader(self, uc, address, size, user):
        ebp = uc.reg_read(self.EBP) & U32
        if ebp != self.frame:
            raise RuntimeError("reader EBP mismatch: 0x%08x != 0x%08x" % (ebp, self.frame))
        self.capture_count += 1

    def _abi_instruction(self, eip):
        raw = bytes(self.uc.mem_read(eip, 2))
        op = raw[0]
        if 0x50 <= op <= 0x5F:
            return True
        if op in _ABI_SIMPLE:
            return True
        if op == 0xFF and ((raw[1] >> 3) & 7) in (2, 3, 4, 5):
            return True
        return False

    def _in_record(self, address):
        for i in range(len(self.rec_lo)):
            if self.rec_lo[i] <= address < self.rec_hi[i]:
                return True
        return False

    def _on_read(self, uc, access, address, size, value, user):
        if not self.recording:
            return
        eip = uc.reg_read(self.EIP)
        if not (READER_BODY_LO <= eip < READER_BODY_HI):
            return
        if self._abi_instruction(eip):
            return
        addr = address & U32
        if not self._in_record(addr):
            return
        self.events.append([0, int(size), addr, int.from_bytes(bytes(uc.mem_read(address,size)),"little") & ((1 << (8 * size)) - 1)])

    def _on_write(self, uc, access, address, size, value, user):
        if not self.recording:
            return
        eip = uc.reg_read(self.EIP)
        if not (READER_BODY_LO <= eip < READER_BODY_HI):
            return
        if self._abi_instruction(eip):
            return
        addr = address & U32
        if not self._in_record(addr):
            return
        self.events.append([1, int(size), addr, int(value) & ((1 << (8 * size)) - 1)])

    # -- memory helpers used by the stubs ----------------------------------
    def _write(self, addr, width, value):
        addr = addr & U32
        self.uc.mem_write(addr, int(value).to_bytes(width, "little"))
        if self.recording and self._in_record(addr):
            self.events.append([1, width, addr, int(value) & ((1 << (8 * width)) - 1)])

    def _emit_call(self, name, args, result):
        if not self.recording:
            return
        self.events.append(["c", name] + [int(a) & U32 for a in args] + [int(result) & U32])

    def _pop(self, name):
        queue = self.current_plan[name]
        index = self.plan_index[name]
        if index >= len(queue):
            raise VerificationError("unplanned controlled call to %s" % name)
        self.plan_index[name] = index + 1
        return queue[index]

    def _stack_args(self, count):
        esp = self.uc.reg_read(self.ESP)
        return list(struct.unpack("<%dI" % count, bytes(self.uc.mem_read(esp + 4, 4 * count))))

    # -- stubs -------------------------------------------------------------
    def _stub_metadata(self, uc, address, size, user):
        args = self._stack_args(5)
        step = self._pop("metadata")
        result = int(step.get("result", 0)) & U32
        self._emit_call("metadata", args, result)
        if result == 0:
            self._write(args[1], 1, int(step["flag"]) & 0xFF)
            self._write(args[2], 4, int(step["stored"]) & U32)
            self._write(args[3], 4, int(step["outlen"]) & U32)
        self.uc.reg_write(self.EAX, result)

    def _stub_alloc(self, uc, address, size, user):
        args = self._stack_args(3)
        step = self._pop("alloc")
        result = int(step["result"]) & U32
        self._emit_call("alloc", args, result)
        self._apply_writes(step.get("writes", []))
        self.uc.reg_write(self.EAX, result)

    def _stub_malloc(self, uc, address, size, user):
        args = self._stack_args(1)
        step = self._pop("malloc")
        result = int(step.get("result", 0)) & U32
        self._emit_call("malloc", args, result)
        self.uc.reg_write(self.EAX, result)

    def _stub_free(self, uc, address, size, user):
        args = self._stack_args(1)
        step = self._pop("free")
        result = int(step.get("result", 0)) & U32
        self._emit_call("free", args, result)
        self._apply_writes(step.get("writes", []))
        self.uc.reg_write(self.EAX, result)

    def _stub_readfile(self, uc, address, size, user):
        args = self._stack_args(5)
        step = self._pop("readfile")
        result = int(step["result"]) & U32
        self._emit_call("readfile", args, result)
        if result != 0:
            offset = int(step.get("offset", 0))
            count = int(step.get("bytes", 0))
            for i in range(count):
                self._write((args[1] + i) & U32, 1, self.current_stored[offset + i])
            self._write(args[3], 4, count & U32)
        self.uc.reg_write(self.EAX, result)

    def _stub_decode(self, uc, address, size, user):
        args = self._stack_args(4)
        step = self._pop("decode")
        result = int(step["result"]) & U32
        self._emit_call("decode", args, result)
        if result == 0:
            dest = int(step["dest"]) & U32
            count = int(step["bytes"])
            fill = step.get("fill")
            for i in range(count):
                value = (i * 7 + 3) & 0xFF if fill is None else int(fill) & 0xFF
                self._write((dest + i) & U32, 1, value)
            self._write(args[1], 4, dest)
        self.uc.reg_write(self.EAX, result)

    def _stub_progress(self, uc, address, size, user):
        args = self._stack_args(3)
        step = self._pop("progress")
        result = int(step.get("result", 0)) & U32
        self._emit_call("progress", args, result)
        self._apply_writes(step.get("writes", []))
        self.uc.reg_write(self.EAX, result)

    def _apply_writes(self, writes):
        for entry in writes:
            kind, key, width, value = entry
            addr = (key & U32) if kind == 0 else ((self.frame + key) & U32)
            self._write(addr, int(width), int(value))

    def _on_code(self, uc, address, size, user):
        handler = self.dispatch.get(address)
        if handler is None or not self.recording:
            return
        handler(uc, address, size, user)

    # -- driver ------------------------------------------------------------
    def run_case(self, case):
        uc = self.uc
        self.zero_regions()
        uc.mem_write(OBJ + 0x08, struct.pack("<I", case["objHandle"] & U32))
        uc.mem_write(OBJ + 0x0C, bytes([0, 1, 1, 1, 1]))
        uc.mem_write(OBJ + 0x0E, bytes([case["globalCrypt"] & 0xFF]))
        uc.mem_write(OBJ + 0x14, struct.pack("<I", case["k1"] & U32))
        uc.mem_write(OBJ + 0x24, bytes([0, case["headerSize"] & 0xFF]))
        uc.mem_write(OBJ + 0x28, struct.pack("<I", HDR))
        for i, byte in enumerate(case.get("header", [])):
            uc.mem_write(HDR + i, bytes([byte & 0xFF]))
        self.current_plan = case["plan"]
        self.plan_index = dict((k, 0) for k in case["plan"])
        self.current_stored = bytes(case.get("stored", []))
        self.events = []
        self.rec_lo = [self.frame - FRAME_WIN, OUT, HDR, HEAP]
        self.rec_hi = [self.frame + FRAME_WIN, OUT + OUT_SPAN, HDR + HDR_SPAN, HEAP + HEAP_SPAN]
        args = [case["index"] & U32, case["allocCB"] & U32, case["outSlots"] & U32,
                case["progressCB"] & U32, case["progressCtx"] & U32]
        before = self.capture_count
        self.recording = True
        result = self.probe.invoke_thiscall_args(uc, READER_ENTRY, OBJ, args,
                                                 count=READER_BUDGET, timeout=0, esp0=ESP0)
        self.recording = False
        if self.capture_count <= before:
            raise RuntimeError("reader frame not captured")
        return {
            "result": int(result) & U32,
            "events": [list(e) for e in self.events],
            "digests": {
                "out": fnv_digest(bytes(uc.mem_read(OUT, OUT_SPAN))),
                "hdr": fnv_digest(bytes(uc.mem_read(HDR, HDR_SPAN))),
                "heap": fnv_digest(bytes(uc.mem_read(HEAP, HEAP_SPAN))),
            },
        }

    def zero_regions(self):
        fill = bytes(ZERO_HI - ZERO_LO)
        self.uc.mem_write(ZERO_LO, fill)
        self.uc.mem_write(OUT, b"\xa5" * OUT_SPAN)
        self.uc.mem_write(HDR, b"\xa5" * HDR_SPAN)
        self.uc.mem_write(HEAP, b"\xa5" * HEAP_SPAN)
        if not (ZERO_LO <= self.frame < ZERO_HI):
            self.uc.mem_write(self.frame - 0x200, bytes(0x400))

    def check_source_image(self):
        image_base = self.pe.image_base
        image_end = image_base + self.pe.size_image
        image = bytearray(self.uc.mem_read(image_base, self.pe.size_image))
        for address, data in self.saved_bytes.items():
            if address < image_base or address + len(data) > image_end:
                continue
            offset = address - image_base
            image[offset:offset + len(data)] = data
        return bytes(image) == self.image_source


# ---------------------------------------------------------------------------
# ordered matrix definition
# ---------------------------------------------------------------------------

def build_ordered_cases(k1):
    def case(name, expected_return, **kw):
        base = {
            "name": name,
            "index": 0,
            "allocCB": ALLOC_STUB,
            "outSlots": OUT,
            "progressCB": 0,
            "progressCtx": 0x12345678,
            "k1": 0,
            "globalCrypt": 0,
            "headerSize": 0,
            "objHandle": 0x42,
            "stored": [],
            "header": [],
            "expectedReturn": expected_return,
            "plan": {"metadata": [], "alloc": [], "malloc": [], "free": [],
                     "readfile": [], "decode": [], "progress": []},
        }
        base.update(kw)
        return base

    def meta(flag, stored, outlen, result=0):
        return {"result": result, "flag": flag, "stored": stored, "outlen": outlen}

    cases = []
    # 1 -- null allocCB: nothing else is reached
    cases.append(case("alloc_cb_null", 5, allocCB=0))
    # 2 -- metadata failure
    cases.append(case("metadata_error", 6,
                      plan={"metadata": [{"result": 1}], "alloc": [], "malloc": [],
                            "free": [], "readfile": [], "decode": [], "progress": []}))
    # 3 -- stored size zero
    cases.append(case("stored_zero", 2,
                      plan={"metadata": [meta(0, 0, 8)], "alloc": [], "malloc": [],
                            "free": [], "readfile": [], "decode": [], "progress": []}))
    # 4 -- output allocation failure
    cases.append(case("alloc_returns_null", 8,
                      plan={"metadata": [meta(0, 4, 8)], "alloc": [{"result": 0}],
                            "malloc": [], "free": [], "readfile": [], "decode": [],
                            "progress": []}))
    # 5 -- malloc failure on the compressed path
    cases.append(case("malloc_fail", 8,
                      plan={"metadata": [meta(0, 16, 8)], "alloc": [{"result": OUT}],
                            "malloc": [{"result": 0}], "free": [], "readfile": [],
                            "decode": [], "progress": []}))
    # 6 -- raw (uncompressed) ReadFile failure
    cases.append(case("read_fail_uncompressed", 7,
                      stored=[0x11, 0x22, 0x33, 0x44],
                      plan={"metadata": [meta(0, 4, 4)], "alloc": [{"result": OUT}],
                            "malloc": [], "free": [], "readfile": [{"result": 0}],
                            "decode": [], "progress": []}))
    # 7 -- compressed ReadFile failure: free must happen before returning 7
    cases.append(case("read_fail_compressed", 7,
                      stored=list(range(16)),
                      plan={"metadata": [meta(0, 16, 8)], "alloc": [{"result": OUT}],
                            "malloc": [{"result": HEAP}], "free": [{"result": 0}],
                            "readfile": [{"result": 0}], "decode": [], "progress": []}))
    # 8 -- decoder failure: free must happen before returning 12
    cases.append(case("decode_fail", 12,
                      stored=list(range(16)),
                      plan={"metadata": [meta(0, 16, 8)], "alloc": [{"result": OUT}],
                            "malloc": [{"result": HEAP}], "free": [{"result": 0}],
                            "readfile": [{"result": 1, "offset": 0, "bytes": 16}],
                            "decode": [{"result": 1}], "progress": []}))
    # 9 -- decoder success, exact free ordering, zero tail boundary
    cases.append(case("decode_ok_zero_tail", 0,
                      stored=list(range(16)),
                      plan={"metadata": [meta(0, 16, 8)], "alloc": [{"result": OUT}],
                            "malloc": [{"result": HEAP}], "free": [{"result": 0}],
                            "readfile": [{"result": 1, "offset": 0, "bytes": 16}],
                            "decode": [{"result": 0, "dest": OUT, "bytes": 8}],
                            "progress": []}))
    # 10 -- tail size zero: ReadFile is skipped entirely
    cases.append(case("zero_tail_uncompressed", 0, headerSize=4,
                      header=[0xAA, 0xBB, 0xCC, 0xDD],
                      plan={"metadata": [meta(0, 4, 4)], "alloc": [{"result": OUT}],
                            "malloc": [], "free": [], "readfile": [], "decode": [],
                            "progress": []}))
    # 11 -- entry flag boundary: prefix decrypt loop runs
    cases.append(case("entryflag_prefix", 0, stored=list(range(8)),
                      plan={"metadata": [meta(1, 8, 8)], "alloc": [{"result": OUT}],
                            "malloc": [], "free": [],
                            "readfile": [{"result": 1, "offset": 0, "bytes": 8}],
                            "decode": [], "progress": []}))
    # 12 -- global crypt boundary: keyed rotate loop
    cases.append(case("globalcrypt_rotate", 0, k1=k1 & U32, globalCrypt=1,
                      stored=list(range(8)),
                      plan={"metadata": [meta(0, 8, 8)], "alloc": [{"result": OUT}],
                            "malloc": [], "free": [],
                            "readfile": [{"result": 1, "offset": 0, "bytes": 8}],
                            "decode": [], "progress": []}))
    # 13 -- progress 0/1 pair
    cases.append(case("progress_zero_one", 0, stored=list(range(8)),
                      progressCB=PROG_STUB,
                      plan={"metadata": [meta(0, 8, 8)], "alloc": [{"result": OUT}],
                            "malloc": [], "free": [],
                            "readfile": [{"result": 1, "offset": 0, "bytes": 8}],
                            "decode": [], "progress": [{"result": 0}, {"result": 0}]}))
    # 14 -- progress mutates frame metadata before the following reads
    cases.append(case("progress_mutates_frame", 0, stored=list(range(4)),
                      progressCB=PROG_STUB,
                      plan={"metadata": [meta(0, 4, 4)], "alloc": [{"result": OUT}],
                            "malloc": [], "free": [],
                            "readfile": [{"result": 1, "offset": 0, "bytes": 4}],
                            "decode": [],
                            "progress": [{"result": 0, "writes": [[1, 0x0F, 1, 1]]},
                                         {"result": 0}]}))
    # 15 -- decoder rewrites the out slot consumed by the following reads
    cases.append(case("decode_mutates_outslot", 0, stored=list(range(16)),
                      plan={"metadata": [meta(0, 16, 8)], "alloc": [{"result": OUT}],
                            "malloc": [{"result": HEAP}], "free": [{"result": 0}],
                            "readfile": [{"result": 1, "offset": 0, "bytes": 16}],
                            "decode": [{"result": 0, "dest": OUT + 0x80, "bytes": 8}],
                            "progress": []}))
    # 16 -- free side effects are observed by the following reads
    cases.append(case("free_mutates_frame", 0, stored=list(range(16)),
                      plan={"metadata": [meta(0, 16, 8)], "alloc": [{"result": OUT}],
                            "malloc": [{"result": HEAP}],
                            "free": [{"result": 0, "writes": [[1, 0x10, 4, 0x11223344]]}],
                            "readfile": [{"result": 1, "offset": 0, "bytes": 16}],
                            "decode": [{"result": 0, "dest": OUT, "bytes": 8}],
                            "progress": []}))
    return cases


# ---------------------------------------------------------------------------
# full native oracle: original 0x491430 with real callees
# ---------------------------------------------------------------------------

def run_full_native(root, exe_path, script_lpk, entries):
    import lpk_media as M
    from pe_min import PE
    from lucifen_vm_micro import map_pe
    from lucifen_thiscall_probe import invoke_thiscall_args
    from lucifen_cdecl_probe import invoke_cdecl
    from lucifen_host_memory import HostMemory
    from lucifen_guest_memory_bridge import GuestMemoryBlocks
    from lucifen_readonly_io_bridge import ReadOnlyFiles
    from lucifen_readonly_io_guest import bridge_ReadFile, bridge_SetFilePointer
    from lucifen_host_version import host_version_ex_a
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESP
    import collections

    lp = M.load(str(script_lpk))
    try:
        k2 = int(lp["k2"]) & U32
        k1 = int(lp["k1"]) & U32
        mm = lp["mm"]
        ts = (struct.unpack_from("<I", mm, 4)[0] ^ k2) & 0xFFFFFF
        index = bytearray(mm[8:8 + ts])
        M.X.decrypt_table(index, k2, M.X.ROTATE_PATTERN)
        plen = index[4]
        trie_start = 10 + plen
        trie_bytes = struct.unpack_from("<I", index, 6 + plen)[0]
        entry_start = trie_start + trie_bytes

        pe = PE(str(exe_path))
        u = map_pe(pe)
        u.mem_map(0, 0x1000)
        u.mem_map(0x1FE0000, 0x20000)
        u.mem_map(0x05000000, 0x100000)
        u.mem_write(0x05000000, bytes(index))
        u.mem_write(0, b"\xff" * 4)
        proxy = {
            0x0200E400: ("HeapCreate", 0x518104, 12),
            0x0200E410: ("HeapDestroy", 0x518108, 4),
            0x0200E420: ("HeapAlloc", 0x51814C, 12),
            0x0200E430: ("HeapFree", 0x518168, 12),
            0x0200E440: ("GlobalAlloc", 0x5181CC, 8),
            0x0200E450: ("GlobalFree", 0x518194, 4),
            0x0200E460: ("GetVersionExA", 0x518278, 4),
            0x0200E470: ("ReadFile", 0x518248, 20),
            0x0200E480: ("SetFilePointer", 0x518244, 16),
        }
        for addr, (name, iat, argc) in proxy.items():
            u.mem_write(iat, struct.pack("<I", addr))
            u.mem_write(addr, b"\xc2" + struct.pack("<H", argc))

        counts = collections.Counter()
        events = []
        rows = []
        heap_handles = {}
        versions = []
        per_entry_calls = []
        with HostMemory() as memory, ReadOnlyFiles([str(script_lpk)]) as files:
            mirror = GuestMemoryBlocks(u, memory)
            token, err = files.open(str(script_lpk))
            if err != 0:
                raise VerificationError("original CPU: cannot open SCRIPT.LPK")

            def hook(uc, a, n, ud):
                name, iat, argc = proxy[a]
                esp = uc.reg_read(UC_X86_REG_ESP)
                ra = struct.unpack("<I", uc.mem_read(esp, 4))[0]
                args = struct.unpack("<%dI" % (argc // 4), uc.mem_read(esp + 4, argc))
                event = {"api": name, "args": list(args), "native_return_address": ra}
                rd = lambda q, k: bytes(uc.mem_read(q, k))
                wr = lambda q, b: uc.mem_write(q, b)
                if name == "HeapCreate":
                    actual = memory.heap_create(*args)
                    if actual == 0:
                        raise VerificationError("HeapCreate failed")
                    value = 0x68000000 + len(heap_handles)
                    heap_handles[value] = actual
                elif name == "HeapDestroy":
                    actual = heap_handles[args[0]]
                    value = int(memory.heap_destroy(actual))
                    del heap_handles[args[0]]
                elif name == "HeapAlloc":
                    actual = memory.heap_alloc(heap_handles[args[0]], args[1], args[2])
                    if actual == 0:
                        raise VerificationError("HeapAlloc failed")
                    value = mirror.bind(actual)
                    event["rounded_allocation_size"] = memory.size(actual)
                elif name == "HeapFree":
                    mirror.sync(args[2])
                    actual = mirror.host_pointer(args[2])
                    value = int(memory.heap_free(heap_handles[args[0]], args[1], actual))
                    mirror.unmap(args[2])
                elif name == "GlobalAlloc":
                    actual = memory.global_alloc(*args)
                    if actual == 0:
                        raise VerificationError("GlobalAlloc failed")
                    value = mirror.bind(actual)
                    event["allocation_size"] = memory.size(actual)
                elif name == "GlobalFree":
                    mirror.sync(args[0])
                    actual = mirror.host_pointer(args[0])
                    memory.global_free(actual)
                    value = 0
                    mirror.unmap(args[0])
                elif name == "GetVersionExA":
                    ok, data, err = host_version_ex_a(rd(args[0], 148))
                    if not ok:
                        raise VerificationError("GetVersionExA failed")
                    wr(args[0], data)
                    value = int(ok)
                    versions.append(list(struct.unpack("<5I", data[:20])))
                elif name == "ReadFile":
                    value, err = bridge_ReadFile(files, rd, wr, *args)
                    if value != 1 or err != 0:
                        raise VerificationError("host ReadFile failed")
                    read = struct.unpack("<I", uc.mem_read(args[3], 4))[0]
                    event["actual_bytes_read"] = read
                    if read != args[2]:
                        raise VerificationError("short host read")
                    mirror.sync(args[1])
                elif name == "SetFilePointer":
                    value, err = bridge_SetFilePointer(files, rd, wr, *args)
                    if err != 0:
                        raise VerificationError("host SetFilePointer failed")
                counts[name] += 1
                event["guest_result"] = value
                events.append(event)
                uc.reg_write(UC_X86_REG_EAX, value)

            handle = u.hook_add(UC_HOOK_CODE, hook, begin=0x0200E400, end=0x0200E48F)
            seh = bytes(u.mem_read(0, 4))
            if invoke_cdecl(u, 0x0050A11A, [1], timeout=0) != 1:
                raise VerificationError("CRT heap init failed")
            if bytes(u.mem_read(0, 4)) != seh:
                raise VerificationError("SEH slot changed")

            reader = 0x100E000
            result = 0x100D000
            if invoke_thiscall_args(u, 0x00490B70, reader, [], timeout=0) != reader:
                raise VerificationError("reader constructor failed")
            u.mem_write(reader + 8, struct.pack("<I", token))
            u.mem_write(reader + 0x0C, bytes([0, 1, 1, 1, 1]))
            u.mem_write(reader + 0x14, struct.pack("<I", k1))
            u.mem_write(reader + 0x18, struct.pack("<I", len(entries)))
            u.mem_write(reader + 0x1C, struct.pack("<II", 0x05000000, 0x05000000 + trie_start))
            u.mem_write(reader + 0x24, bytes([0, 0]))
            u.mem_write(reader + 0x28, struct.pack("<II", 0x05000000 + 5, 0x05000000 + entry_start))
            u.mem_write(reader + 0x34, bytes([0]) * 8)

            source_image = bytes(u.mem_read(pe.image_base, pe.size_image))
            for entry in entries:
                idx = entry["index"]
                out_size = entry["decoded_size"]
                before = len(events)
                u.mem_write(result, b"\xd5" * 8)
                rc = invoke_thiscall_args(u, 0x00491430, reader,
                                          [idx, 0x00491E20, result, 0, 0],
                                          timeout=0, count=out_size * 80 + 100000)
                if rc != 0:
                    raise VerificationError("original 0x491430 rc=%d on %s" % (rc, entry["name"]))
                if bytes(u.mem_read(0, 4)) != seh:
                    raise VerificationError("SEH slot changed after reader call")
                guestptr, size = struct.unpack("<II", u.mem_read(result, 8))
                if size != out_size:
                    raise VerificationError("size mismatch on %s" % entry["name"])
                if mirror.size(guestptr) != out_size:
                    raise VerificationError("host allocation size mismatch on %s" % entry["name"])
                decoded = mirror.sync(guestptr)
                if decoded != entry["expected"]:
                    raise VerificationError("native plain mismatch on %s" % entry["name"])
                if bytes(u.mem_read(pe.image_base, pe.size_image)) != source_image:
                    raise VerificationError("PE guest image changed")
                if bytes(u.mem_read(0x05000000, len(index))) != bytes(index):
                    raise VerificationError("guest index table changed")
                calls = events[before:]
                invoke_cdecl(u, 0x00491E50, [result], timeout=0)
                if bytes(u.mem_read(result, 4)) != b"\x00" * 4:
                    raise VerificationError("output context not released on %s" % entry["name"])
                plan = [x["api"] for x in calls]
                want = ["SetFilePointer", "GlobalAlloc"]
                want += (["HeapAlloc", "ReadFile", "HeapFree"] if entry["compressed"] else ["ReadFile"])
                if plan != want:
                    raise VerificationError("host call plan %r != %r on %s"
                                            % (plan, want, entry["name"]))
                read_call = next(x for x in calls if x["api"] == "ReadFile")
                if read_call["actual_bytes_read"] != entry["stored_size"]:
                    raise VerificationError("short read on %s" % entry["name"])
                per_entry_calls.append(list(plan))
                rows.append({
                    "name": entry["name"],
                    "index": idx,
                    "stored_size": entry["stored_size"],
                    "decoded_size": out_size,
                    "compressed": entry["compressed"],
                    "stored_offset": entry["stored_offset"],
                    "stored_sha256": sha256_bytes(entry["stored"]),
                    "plain_sha256": sha256_bytes(decoded),
                    "source_sha256": sha256_bytes(entry["expected"]),
                    "host_call_plan": list(plan),
                })
            if getattr(memory, "_blocks", None):
                raise VerificationError("host memory leak")
            if getattr(mirror, "live_count", 0) != 0:
                raise VerificationError("guest mirror leak")
            if files.close(token) != (True, 0):
                raise VerificationError("host close failed")
            u.hook_del(handle)
        if bytes(u.mem_read(pe.image_base, pe.size_image)) != source_image:
            raise VerificationError("PE guest image changed after the run")
        summary = {
            "cases": len(rows),
            "api_counts": dict(counts),
            "host_version": versions[0] if versions else None,
            "compressed": sum(1 for r in rows if r["compressed"]),
            "decoded_bytes": sum(r["decoded_size"] for r in rows),
        }
        if counts["GlobalAlloc"] != len(rows) or counts["GlobalFree"] != len(rows):
            raise VerificationError("GlobalAlloc/Free count mismatch")
        if counts["HeapAlloc"] != counts["HeapFree"]:
            raise VerificationError("HeapAlloc/Free count mismatch")
        return rows, summary, per_entry_calls
    finally:
        close_quietly(lp.get("mm"))
        close_quietly(lp.get("f"))


# ---------------------------------------------------------------------------
# TJS2 payload emission
# ---------------------------------------------------------------------------

def tjs(value):
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(tjs(v) for v in value) + "]"
    if isinstance(value, dict):
        return "%[" + ",".join(json.dumps(k, ensure_ascii=False) + "=>" + tjs(v)
                                 for k, v in value.items()) + "]"
    raise TypeError("cannot emit %r" % type(value))


def emit_ordered_payload(cases, results, frame, expected_cases):
    records = []
    for case, outcome in zip(cases, results):
        records.append({
            "name": case["name"],
            "index": case["index"],
            "allocCB": case["allocCB"],
            "outSlots": case["outSlots"],
            "progressCB": case["progressCB"],
            "progressCtx": case["progressCtx"],
            "k1": case["k1"],
            "globalCrypt": case["globalCrypt"],
            "headerSize": case["headerSize"],
            "objHandle": case["objHandle"],
            "stored": list(case.get("stored", [])),
            "header": list(case.get("header", [])),
            "plan": case["plan"],
            "expectedReturn": outcome["result"],
            "expected": outcome["events"],
            "hOut": outcome["digests"]["out"],
            "hHdr": outcome["digests"]["hdr"],
            "hHeap": outcome["digests"]["heap"],
        })
    payload = {
        "mode": "ordered",
        "expected_cases": expected_cases,
        "frame": frame,
        "obj": OBJ,
        "out": OUT,
        "hdr": HDR,
        "heap": HEAP,
        "out_span": OUT_SPAN,
        "hdr_span": HDR_SPAN,
        "heap_span": HEAP_SPAN,
        "frame_win": FRAME_WIN,
        "ordered": records,
    }
    return "global.RLPKPayload = " + tjs(payload) + ";\n"


def emit_integration_payload(meta, chunk):
    entries = []
    for entry in chunk:
        entries.append({
            "name": entry["name"],
            "index": entry["index"],
            "stored_offset": entry["stored_offset"],
            "stored_size": entry["stored_size"],
            "decoded_size": entry["decoded_size"],
            "compressed": entry["compressed"],
            "stored": list(entry["stored"]),
            "expected": list(entry["expected"]),
        })
    payload = {
        "mode": "integration",
        "expected_cases": len(entries),
        "k1": meta["k1"],
        "entry_count": meta["entry_count"],
        "trie_start": meta["trie_start"],
        "entry_start": meta["entry_start"],
        "index_bytes": meta["index_bytes"],
        "index_addr": INDEX_ADDR,
        "out_base": OUT_BASE,
        "alloc_cb": ALLOC_STUB,
        "progress_cb": PROG_STUB,
        "read_thunk": READFILE_IAT,
        "setfile_thunk": SETFILE_IAT,
        "obj": OBJ,
        "frame": (ESP0 - 4) & 0xffffffff,
        "entries": entries,
    }
    return "global.RLPKPayload = " + tjs(payload) + ";\n"


# ---------------------------------------------------------------------------
# strict console-log judging
# ---------------------------------------------------------------------------

def judge_log(text, nonce, expected_cases):
    errors = []
    lines = []
    for raw in text.replace("\x00", "").splitlines():
        line = raw.strip()
        if (len(line) >= 9 and line[0:2].isdigit() and line[2] == ":" and
                line[3:5].isdigit() and line[5] == ":" and line[6:8].isdigit() and
                line[8] == " "):
            line = line[9:]
        lines.append(line)
    normalized_text = "\n".join(lines)
    begin_count = normalized_text.count("C0_BEGIN " + nonce)
    if begin_count != 1:
        errors.append("begin_marker=%d" % begin_count)
    case_pass = {}
    for line in lines:
        if not line.startswith("C0_CASE " + nonce + " "):
            continue
        parts = line.split()
        if len(parts) < 4:
            errors.append("malformed_case_line")
            continue
        name = parts[2]
        verdict = parts[3]
        if name in case_pass:
            errors.append("duplicate_case:%s" % name)
        case_pass[name] = verdict
    if len(case_pass) != expected_cases:
        errors.append("case_count=%d expected=%d" % (len(case_pass), expected_cases))
    for name, verdict in case_pass.items():
        if verdict != "PASS":
            errors.append("case_failed:%s" % name)
    verdict_lines = []
    for line in lines:
        if line.startswith("C0_VERDICT " + nonce + " "):
            verdict_lines.append(line)
    passed = 0
    total = 0
    if len(verdict_lines) == 0:
        errors.append("missing_verdict")
    elif len(verdict_lines) > 1:
        errors.append("duplicate_verdict")
    else:
        parts = verdict_lines[0].split()
        if len(parts) != 4:
            errors.append("malformed_verdict")
        else:
            state = parts[2]
            counts = parts[3].split("/")
            if len(counts) != 2 or not counts[0].isdecimal() or not counts[1].isdecimal():
                errors.append("malformed_verdict")
            else:
                passed = int(counts[0])
                total = int(counts[1])
                if passed < 0 or total < 0:
                    errors.append("malformed_verdict")
                elif state != "PASS" or passed != expected_cases or total != expected_cases:
                    errors.append("verdict=%s %d/%d" % (state, passed, total))
    if "C0_FAIL " + nonce in normalized_text:
        errors.append("target_exception")
    return {"ok": not errors, "errors": errors, "passed": passed, "total": total,
            "cases": len(case_pass)}


# ---------------------------------------------------------------------------
# target job execution
# ---------------------------------------------------------------------------

def run_engine(engine, game, savedata, nonce, job_dir, expected_cases):
    import performance_runtime
    evidence = job_dir / "evidence"
    evidence.mkdir(parents=True, exist_ok=True)
    argv = [str(engine), str(game), "-datapath=" + str(savedata) + os.sep,
            "-readencoding=UTF-8", "-startup=startup.tjs", "-userconf=no"]
    started_ns = time.time_ns()
    process = performance_runtime.execute(argv, job_dir, EXECUTE_TIMEOUT, evidence)
    log_path = savedata / "krkr.console.log"
    raw = log_path.read_bytes() if log_path.is_file() else b""
    text = raw.decode("utf-16", errors="replace") if raw.startswith(b"\xff\xfe") \
        else raw.decode("utf-16-le", errors="replace")
    (evidence / "krkr.console.log").write_bytes(raw)
    (evidence / "console.utf8.txt").write_text(text, encoding="utf-8")
    fresh = log_path.is_file() and log_path.stat().st_mtime_ns >= started_ns
    judged = judge_log(text, nonce, expected_cases)
    ok = bool(judged["ok"] and fresh and process.get("returncode") == 0
              and not process.get("timed_out") and process.get("cleanup_ok"))
    return {
        "ok": ok,
        "judged": judged,
        "fresh": fresh,
        "console_sha256": sha256_bytes(raw),
        "start_ns": started_ns,
        "nonce": nonce,
        "process": {"returncode": process.get("returncode"),
                    "timed_out": bool(process.get("timed_out")),
                    "cleanup_ok": bool(process.get("cleanup_ok")),
                    "launch_error": process.get("launch_error"),
                    "pid": process.get("pid")},
    }


STARTUP_TEMPLATE = (
    "Debug.startLogToFile();\n"
    "try {\n"
    "  Scripts.execStorage('r_lpk_reader.tjs');\n"
    "  Scripts.execStorage('r_lpk_codec.tjs');\n"
    "  Scripts.execStorage('r_lpk_record.tjs');\n"
    "  Scripts.execStorage('r_lpk_reader_fixture.tjs');\n"
    "  Scripts.execStorage('r_lpk_reader_payload.tjs');\n"
    "  global.C0Nonce = \"%s\";\n"
    "  RLPKFixtureMain();\n"
    "} catch(e) {\n"
    "  Debug.message('C0_FAIL ' + global.C0Nonce + ' ' + "
    "((typeof e == 'Object') ? e.message : ('' + e)));\n"
    "}\n"
    "System.exit();\n"
)


def build_job(context, job):
    root = context["root"]
    run_dir = context["run_dir"]
    key = job["key"]
    job_dir = run_dir / "jobs" / key
    verdict = {
        "key": key,
        "kind": job["kind"],
        "expected_cases": job["expected_cases"],
        "bits": None,
        "passed": False,
        "arches": {},
        "sources": [],
    }
    (job_dir).mkdir(parents=True, exist_ok=True)
    provenance = []
    try:
        for name in SDK_FILES:
            src = context["sdk_dir"] / name
            provenance.append({"name": name,
                               "source": rel_posix(src, root),
                               "source_sha256": sha256_file(src)})
        provenance.append({"name": "r_lpk_reader_fixture.tjs",
                           "source": rel_posix(context["fixture"], root),
                           "source_sha256": sha256_file(context["fixture"])})
        verdict["sources"] = provenance
        for arch, engine in (("32", context["engine32"]), ("64", context["engine64"])):
            arch_dir = job_dir / ("engine" + arch)
            game = arch_dir / "game"
            savedata = arch_dir / "savedata"
            evidence = arch_dir / "evidence"
            game.mkdir(parents=True, exist_ok=True)
            savedata.mkdir(parents=True, exist_ok=True)
            evidence.mkdir(parents=True, exist_ok=True)
            for name in SDK_FILES:
                shutil.copyfile(context["sdk_dir"] / name, game / name)
            shutil.copyfile(context["fixture"], game / "r_lpk_reader_fixture.tjs")
            (game / "r_lpk_reader_payload.tjs").write_text(job["payload"], encoding="utf-8",
                                                            newline="\n")
            nonce = uuid.uuid4().hex
            (game / "startup.tjs").write_text(STARTUP_TEMPLATE % nonce, encoding="utf-8",
                                              newline="\n")
            outcome = run_engine(engine, game, savedata, nonce, arch_dir, job["expected_cases"])
            outcome["engine"] = rel_posix(engine, root)
            outcome["engine_sha256"] = sha256_file(engine)
            verdict["arches"][arch] = outcome
        verdict["passed"] = all(v["ok"] for v in verdict["arches"].values())
    except Exception as exc:  # noqa: BLE001
        verdict["passed"] = False
        verdict["error"] = "%s: %s" % (type(exc).__name__, exc)
        verdict["traceback"] = traceback.format_exc()[-4000:]
    out_path = run_dir / "evidence" / (key + ".verdict.json")
    out_path.write_text(json.dumps(verdict, ensure_ascii=False, indent=2), encoding="utf-8")
    return verdict


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def parse_args(argv):
    parser = argparse.ArgumentParser(prog="r_lpk_reader_verify.py",
                                     description="ISSUE-20261011-02 C module verification "
                                                 "(original x86 0x491430 vs krkrZ target)")
    parser.add_argument("--run-dir", required=True,
                        help="fresh directory under 临时/ or 子代理工作区/; must not exist")
    parser.add_argument("--sdk-dir", default=None, help="directory holding the three SDk files")
    parser.add_argument("--fixture", default=None, help="explicit r_lpk_reader_fixture.tjs path")
    parser.add_argument("--exe", default=None, help="original ORETUBAR.EXE path")
    parser.add_argument("--script-lpk", default=None, help="original SCRIPT.LPK path")
    parser.add_argument("--source-dir", default=None, help="R 版 SCRIPT plain corpus directory")
    parser.add_argument("--engine32", default=None)
    parser.add_argument("--engine64", default=None)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--files-per-job", type=int, default=8)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    summary = {
        "schema": "r_lpk_reader_verify/1",
        "issue": "ISSUE-20261011-02-original-fidelity",
        "scope": "original x86 0x491430 controlled-callee ordered IO + real full SCRIPT replay",
        "passed": False,
        "failures": [],
        "notes": [],
    }
    run_dir = None
    try:
        if args.concurrency <= 0:
            raise InputError("--concurrency must be a positive integer")
        if args.files_per_job <= 0:
            raise InputError("--files-per-job must be a positive integer")
        root, guard = resolve_workspace()
        bootstrap_paths(root)
        run_dir = prepare_run_dir(root, guard, args.run_dir)
        summary["run_dir"] = rel_posix(run_dir, root)
        tool_path = Path(__file__).resolve()
        summary["tool_path"] = rel_posix(tool_path, root)
        summary["tool_sha256"] = sha256_file(tool_path)

        sdk_dir = Path(args.sdk_dir) if args.sdk_dir else root.joinpath(*SDK_REL)
        fixture = Path(args.fixture) if args.fixture else root.joinpath(*FIXTURE_REL)
        exe = Path(args.exe) if args.exe else root.joinpath(*SETUP_REL) / "ORETUBAR.EXE"
        script_lpk = Path(args.script_lpk) if args.script_lpk else root.joinpath(*SETUP_REL) / SCRIPT_LPK_NAME
        source_dir = Path(args.source_dir) if args.source_dir else root.joinpath(*SOURCE_REL)
        engine32 = Path(args.engine32) if args.engine32 else root.joinpath(*KRRKZ_REL) / (ENGINE_FMT % 32)
        engine64 = Path(args.engine64) if args.engine64 else root.joinpath(*KRRKZ_REL) / (ENGINE_FMT % 64)
        for path in [exe, script_lpk, fixture, engine32, engine64] + [sdk_dir / n for n in SDK_FILES]:
            if not path.is_file():
                raise InputError("missing required file: %s" % path)
        for path in [exe, script_lpk, fixture] + [sdk_dir / n for n in SDK_FILES]:
            if not is_inside(path.resolve(), root):
                raise BoundaryError("input outside the workspace: %s" % path)

        summary["exe_sha256"] = sha256_file(exe)
        if summary["exe_sha256"] != ORETUBAR_SHA256:
            raise InputError("ORETUBAR.EXE sha256 mismatch: %s" % summary["exe_sha256"])
        summary["fixture_sha256"] = sha256_file(fixture)
        summary["sdk_sha256"] = dict((n, sha256_file(sdk_dir / n)) for n in SDK_FILES)

        meta, entries = read_script_index(root, script_lpk)
        meta["script_lpk_size"] = os.path.getsize(str(script_lpk))
        summary["script"] = {
            "file": rel_posix(script_lpk, root),
            "file_size": meta["script_lpk_size"],
            "header_hex": meta["header_hex"],
            "index_offset": meta["index_offset"],
            "index_size": meta["index_size"],
            "encrypted_index_sha256": meta["encrypted_index_sha256"],
            "decrypted_table_sha256": meta["decrypted_table_sha256"],
            "trie_start": meta["trie_start"],
            "entry_start": meta["entry_start"],
            "entry_count": meta["entry_count"],
        }
        for entry in entries:
            src = source_dir / entry["name"]
            if not src.is_file():
                raise InputError("missing source plain: %s" % src)
            expected = src.read_bytes()
            if len(expected) != entry["decoded_size"]:
                raise VerificationError("source size mismatch on %s" % entry["name"])
            entry["expected"] = expected
            entry["stored_sha256"] = sha256_bytes(entry["stored"])
            entry["source_sha256"] = sha256_bytes(expected)

        # ---- ordered oracle -------------------------------------------
        log("ordered oracle ...")
        ordered_cases = build_ordered_cases(meta["k1"])
        oracle = OrderedOracle(str(exe))
        ordered_results = []
        try:
            for case in ordered_cases:
                if oracle.frame is None:
                    raise VerificationError("frame capture hook did not fire")
                outcome = oracle.run_case(case)
                if outcome["result"] != case["expectedReturn"]:
                    raise VerificationError("case %s returned %d, expected %d"
                                            % (case["name"], outcome["result"],
                                               case["expectedReturn"]))
                ordered_results.append(outcome)
            if not oracle.check_source_image():
                raise VerificationError("PE guest image changed during the ordered matrix")
            frame = oracle.frame
        finally:
            oracle.close()
        summary["ordered"] = {"cases": len(ordered_cases), "frame": frame}

        # ---- full native oracle ---------------------------------------
        log("full native oracle (446) ...")
        native_rows, native_summary, native_plans = run_full_native(root, exe, script_lpk, entries)
        native_by_name = dict((r["name"], r) for r in native_rows)
        for entry in entries:
            row = native_by_name.get(entry["name"])
            if row is None or row["plain_sha256"] != entry["source_sha256"]:
                raise VerificationError("native/source mismatch on %s" % entry["name"])
        summary["native"] = {
            "cases": len(native_rows),
            "api_counts": native_summary["api_counts"],
            "compressed": native_summary["compressed"],
            "decoded_bytes": native_summary["decoded_bytes"],
            "stored_chain_sha256": sha256_bytes("".join(r["stored_sha256"] for r in native_rows).encode()),
            "plain_chain_sha256": sha256_bytes("".join(r["plain_sha256"] for r in native_rows).encode()),
        }

        # ---- jobs ------------------------------------------------------
        jobs = []
        jobs.append({"key": "ordered", "kind": "ordered",
                     "expected_cases": len(ordered_cases),
                     "payload": emit_ordered_payload(ordered_cases, ordered_results, frame,
                                                     len(ordered_cases))})
        for start in range(0, len(entries), args.files_per_job):
            chunk = entries[start:start + args.files_per_job]
            key = "full-%04d-%04d" % (start, start + len(chunk) - 1)
            jobs.append({"key": key, "kind": "integration",
                         "expected_cases": len(chunk),
                         "payload": emit_integration_payload(meta, chunk)})
        for job in jobs:
            side = run_dir / "sidecars" / job["key"]
            side.mkdir(parents=True, exist_ok=True)
            (side / "r_lpk_reader_payload.tjs").write_text(job["payload"], encoding="utf-8",
                                                           newline="\n")

        context = {"root": root, "run_dir": run_dir, "sdk_dir": sdk_dir,
                   "fixture": fixture, "engine32": engine32, "engine64": engine64}
        log("running %d jobs x 2 arches (concurrency %d) ..."
            % (len(jobs), args.concurrency))
        verdicts = []
        gate_passed = True
        # 先同步完成 jobs[0] ordered 与 jobs[1] 首批 integration 的双架构；
        # 任一失败或抛异常即记明确失败 verdict 并停止其余任务，不误报未执行项通过。
        for gate_index in (0, 1):
            gate_job = jobs[gate_index]
            try:
                gate_result = build_job(context, gate_job)
            except Exception as exc:  # noqa: BLE001
                verdicts.append({"key": gate_job["key"], "passed": False,
                                 "error": "%s: %s" % (type(exc).__name__, exc)})
                gate_passed = False
                break
            verdicts.append(gate_result)
            if not gate_result.get("passed"):
                gate_passed = False
                break
        if gate_passed:
            remaining = jobs[2:]
            with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as pool:
                futures = [pool.submit(build_job, context, job) for job in remaining]
                for job, future in zip(remaining, futures):
                    try:
                        verdicts.append(future.result())
                    except Exception as exc:  # noqa: BLE001
                        verdicts.append({"key": job["key"], "passed": False,
                                         "error": "%s: %s" % (type(exc).__name__, exc)})
        verdicts.sort(key=lambda v: v.get("key", ""))

        expected_by_key = dict((j["key"], j["expected_cases"]) for j in jobs)
        failures = []
        arch_cases = {"32": 0, "64": 0}
        for verdict in verdicts:
            if verdict.get("key") not in expected_by_key:
                failures.append({"key": verdict.get("key"), "error": "unexpected job"})
                continue
            if not verdict.get("passed"):
                failures.append({"key": verdict["key"],
                                 "error": verdict.get("error"),
                                 "arches": dict((a, {"ok": v.get("ok"),
                                                     "judged": v.get("judged")})
                                                for a, v in verdict.get("arches", {}).items())})
                continue
            for arch, outcome in verdict.get("arches", {}).items():
                arch_cases[arch] += int(outcome["judged"]["cases"])
        seen = set(v.get("key") for v in verdicts)
        for key in expected_by_key:
            if key not in seen:
                failures.append({"key": key, "error": "missing job"})
        for arch in ("32", "64"):
            expected_total = len(ordered_cases) + len(entries)
            if arch_cases[arch] != expected_total:
                failures.append({"key": "arch-%s" % arch,
                                 "error": "case total %d != %d" % (arch_cases[arch],
                                                                    expected_total)})

        summary["jobs"] = [{"key": v.get("key"), "passed": bool(v.get("passed")),
                            "expected_cases": expected_by_key.get(v.get("key")),
                            "arches": dict((a, {"ok": o.get("ok"),
                                                "fresh": o.get("fresh"),
                                                "start_ns": o.get("start_ns"),
                                                "nonce": o.get("nonce"),
                                                "console_sha256": o.get("console_sha256"),
                                                "engine_sha256": o.get("engine_sha256"),
                                                "process": o.get("process"),
                                                "judged": o.get("judged")})
                                           for a, o in v.get("arches", {}).items())}
                           for v in verdicts]
        summary["arch_case_totals"] = arch_cases
        summary["failures"] = failures
        summary["passed"] = bool(not failures and len(verdicts) == len(jobs))
        (run_dir / "receipt.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                               encoding="utf-8")
        if summary["passed"]:
            log("PASS: ordered matrix (%d) + full corpus (%d) on both arches"
                % (len(ordered_cases), len(entries)))
            return EXIT_OK
        log("FAIL: see receipt.json")
        return EXIT_FAIL
    except InputError as exc:
        summary["failures"].append({"kind": "input", "detail": str(exc)})
        log("INPUT-ERROR: %s" % exc)
        _write_receipt(run_dir, summary)
        return EXIT_INPUT
    except VerificationError as exc:
        summary["failures"].append({"kind": "verification", "detail": str(exc)})
        log("VERIFICATION-ERROR: %s" % exc)
        _write_receipt(run_dir, summary)
        return EXIT_FAIL
    except Exception as exc:  # noqa: BLE001
        summary["failures"].append({"kind": "internal",
                                    "detail": "%s: %s" % (type(exc).__name__, exc),
                                    "traceback": traceback.format_exc()[-4000:]})
        log("INTERNAL-ERROR: %s" % exc)
        _write_receipt(run_dir, summary)
        return EXIT_FAIL


def _write_receipt(run_dir, summary):
    summary["finished_unix"] = int(time.time())
    if run_dir is None:
        print(json.dumps({"passed": False, "failures": summary["failures"]},
                         ensure_ascii=False))
        return
    Path(run_dir, "receipt.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                              encoding="utf-8")
    print(json.dumps({"passed": summary["passed"], "receipt": str(Path(run_dir, "receipt.json"))},
                     ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
