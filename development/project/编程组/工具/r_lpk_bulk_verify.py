#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""r_lpk_bulk_verify.py — whole-archive LPK trie lookup conformance harness.

Issue : ISSUE-20261011-02-original-fidelity
Scope : trie lookup ONLY.  This is not archive decompression, not story
        playback and not a complete game run.

What it does
------------
1. Reads the eight real backups under ``备份/我们没有翅膀R-安装介质/SET_UP/*.LPK``
   with the existing ``lpk_media`` reader and rebuilds the *decrypted* LPK
   index table using the existing ``decrypt_table`` / ``traverse_index``
   helpers (no private decryption is invented here).  Only the index range is
   ever copied; the multi-GB payload is never touched.
2. Derives one expected lookup index per entry from the mature entry
   positions, cross-checks that value against the original x86 entry point
   ``0x4F9A20`` executed on Unicorn, and adds three names per archive that are
   provably absent from that archive index.
3. Re-emits each archive's decrypted table plus per-chunk case lists as
   numeric TJS2 input, runs them through the krkrZ target interpreter
   (``tvpwin32.exe`` / ``tvpwin64.exe``), one chunk per process, and compares
   the returned index with the native expectation.

Boundary rules
--------------
* Everything created lives under ``--run-dir``, which must be a fresh
  directory inside the workspace, under ``临时/`` or ``子代理工作区/``.
* ``--run-dir`` must not exist yet; no ancestor may be a reparse point
  (junction / symlink).
* The original install media is opened read-only.  ``ORETUBAR.EXE`` is never
  launched by the operating system and no DLL is ever loaded from it; only
  Unicorn executes its bytes.
* No cache is written outside the workspace, and nothing is written to C: or
  to the system temp directory.
* The 60 second per-process budget is fixed and is never relaxed.  A timeout
  is recorded as a failure with the suggestion to lower ``--chunk-size``; it
  is never retried automatically and never reported as a pass.
"""

import argparse
import concurrent.futures
import hashlib
import importlib.util
import json
import os
import shutil
import stat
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
LPK_TRIE_ENTRY = 0x4F9A20
LPK_TRIE_ENTRY_BUDGET = 50000
U32 = 0xFFFFFFFF
REPARSE_POINT = 0x400

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_INPUT = 2

EXECUTE_TIMEOUT = 60
DEFAULT_CHUNK = 1024
DEFAULT_CONCURRENCY = 4

EXPECTED_ARCHIVES = 8
EXPECTED_ENTRIES = 24607
EXPECTED_CASES = EXPECTED_ENTRIES + EXPECTED_ARCHIVES * 3  # 24631

# The three probe names must be absent from every real archive before use.
MISSING_NAMES = (b"__absent__.missing", b"__absent__/file", b"")

PROJECT = "我们没有翅膀——格雷塔迦露德与柳木原"
SDK_REL = ("工程", PROJECT, "编程组", "原作忠实层", "R", "r_lpk_entry.tjs")
HARNESS_DIR_REL = ("子代理工作区", "ISSUE-20261011-02", "r-target-lpk-entity-20261018")
DEFAULT_FIXTURE_REL = HARNESS_DIR_REL + ("r_lpk_bulk_fixture.tjs",)
KRRKZ_REL = ("工具", "krkrz", "krkrz_20171225")
SETUP_REL = ("备份", "我们没有翅膀R-安装介质", "SET_UP")
ENGINE_FMT = "tvpwin{bits}.exe"

# Synthetic guest layout for the original x86 entry point.  Kept as module
# constants so root can shift them if the PE image mapping ever collides.
TABLE_BASE = 0x04000000
NAME_BASE = 0x010F0000
NAME_SPAN = 256
NAME_GUARD = 0xD5

# Regions that lucifen_vm_micro.map_pe already maps for the original guest.
PE_NAME_BASE = 0x01000000
PE_NAME_END = 0x01100000
CDECL_STACK_BASE = 0x02000000
CDECL_STACK_END = 0x02010000

# The original lookup may write only the cdecl stack window.
NATIVE_WRITABLE = ((CDECL_STACK_BASE, CDECL_STACK_END),)
PE_DIGEST_MAX = 64 << 20

# Emission budget for one generated TJS2 part file (bytes of source).
TJS_PART_LIMIT = 200000

PRINT_LOCK = threading.Lock()


# ---------------------------------------------------------------------------
# errors
# ---------------------------------------------------------------------------


class InputError(Exception):
    """Bad invocation, bad path, or a missing precondition.  Exit code 2."""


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


def slug(text):
    out = []
    for ch in str(text):
        if ch.isalnum() or ch in "-_.":
            out.append(ch)
        else:
            out.append("_")
    value = "".join(out)
    return value or "x"


def rel_posix(path, root):
    try:
        return Path(path).resolve().relative_to(root).as_posix()
    except Exception:
        return str(path)


def close_quietly(obj):
    if obj is None:
        return
    try:
        obj.close()
    except Exception:
        pass


def is_inside(child, parent):
    try:
        return child == parent or child.is_relative_to(parent)
    except AttributeError:  # pragma: no cover - py<3.9 fallback
        child_parts = child.resolve().parts
        parent_parts = parent.resolve().parts
        return child_parts[: len(parent_parts)] == parent_parts


def is_reparse_point(path):
    try:
        info = os.lstat(path)
    except OSError:
        return False
    if getattr(info, "st_file_attributes", 0) & REPARSE_POINT:
        return True
    try:
        return path.is_symlink()
    except OSError:
        return False


# ---------------------------------------------------------------------------
# workspace discovery and write boundary
# ---------------------------------------------------------------------------


def find_workspace():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "AGENTS.md").is_file() and (parent / "Galgame.md").is_file():
            return parent
    raise BoundaryError(
        "workspace root (AGENTS.md + Galgame.md) not found above %s" % here
    )


def bridge_workspace_path(root):
    """Load the existing workspace_path guard and validate the workspace root.

    The helper's exact signature is
    ``workspace_path(value, *, file=False, directory=False)``; it is called
    with an explicit ``directory=True`` so a zero-argument guess or a
    swallowed TypeError cannot mask a wrong interface.
    """
    bridge = root / ".codex" / "agents" / "run-editor-easy.py"
    if not bridge.is_file():
        raise InputError("workspace_path bridge not found: %s" % bridge)
    try:
        spec = importlib.util.spec_from_file_location("_r_lpk_bulk_bridge", bridge)
        if spec is None or spec.loader is None:
            raise InputError("cannot load workspace_path bridge: %s" % bridge)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except InputError:
        raise
    except Exception as exc:
        raise InputError(
            "workspace_path bridge failed to load: %s: %s" % (type(exc).__name__, exc)
        )
    fn = getattr(module, "workspace_path", None)
    if not callable(fn):
        raise InputError("workspace_path helper is unavailable in %s" % bridge)
    try:
        value = fn(root, directory=True)
    except Exception as exc:
        raise BoundaryError(
            "workspace_path rejected the workspace root: %s: %s"
            % (type(exc).__name__, exc)
        )
    return Path(value).resolve()


def resolve_workspace():
    local = find_workspace()
    bridged = bridge_workspace_path(local)
    if bridged != local:
        raise BoundaryError(
            "workspace_path guard mismatch: bridge=%s discovered=%s" % (bridged, local)
        )
    return local


def reject_reparse_ancestors(root, target):
    if not is_inside(target, root):
        raise BoundaryError("path escapes workspace: %s" % target)
    root_drive = os.path.splitdrive(str(root))[0].lower()
    target_drive = os.path.splitdrive(str(target))[0].lower()
    if root_drive != target_drive:
        raise BoundaryError("cross-drive path rejected: %s" % target)
    if is_reparse_point(root):
        raise BoundaryError("workspace root is a reparse point: %s" % root)
    rel = target.relative_to(root)
    cursor = root
    for part in rel.parts:
        cursor = cursor / part
        if cursor.exists() and is_reparse_point(cursor):
            raise BoundaryError("reparse-point ancestor rejected: %s" % cursor)


def prepare_run_dir(root, raw):
    target = Path(raw)
    if not target.is_absolute():
        target = root / target
    literal = Path(os.path.abspath(str(target)))
    reject_reparse_ancestors(root, literal)
    resolved = literal.resolve()
    reject_reparse_ancestors(root, resolved)
    rel = resolved.relative_to(root)
    top = rel.parts[0] if rel.parts else ""
    if top not in ("临时", "子代理工作区"):
        raise BoundaryError(
            "--run-dir must live under 临时/ or 子代理工作区/ (got %s)" % rel.as_posix()
        )
    if resolved.exists():
        raise BoundaryError("--run-dir already exists, refusing to reuse: %s" % resolved)
    resolved.mkdir(parents=True)
    for name in ("jobs", "evidence", "native", "sidecars"):
        (resolved / name).mkdir(parents=True, exist_ok=True)
    return resolved


def bootstrap_paths(root):
    g = root / "工程" / PROJECT / "编程组"
    for candidate in (
        g / "逆向引擎",
        g / "工具",
        root / "工具" / "unicorn-2.1.4-py314",
        root / "工程" / "我们没有翅膀R" / "工具",
    ):
        if candidate.is_dir():
            text = str(candidate)
            if text not in sys.path:
                sys.path.append(text)


# ---------------------------------------------------------------------------
# original x86 side (Unicorn + pe_min + lucifen_vm_micro + lucifen_cdecl_probe)
# ---------------------------------------------------------------------------

# NativeHost talks to exactly three helpers and never probes for others.


class NativeHost(object):
    """Minimal read-only host around the original x86 LPK trie entry point.

    Only ``pe_min.PE``, ``lucifen_vm_micro.map_pe``,
    ``lucifen_cdecl_probe.invoke_cdecl`` and Unicorn are used.  The EXE is
    opened read-only, is never launched by the OS and no DLL is loaded.
    """

    def __init__(self, root):
        self.root = root
        exe_path = root.joinpath(*SETUP_REL) / "ORETUBAR.EXE"
        if not exe_path.is_file():
            raise InputError("original EXE missing: %s" % exe_path)
        self.exe_path = exe_path
        self.exe_sha256 = sha256_file(exe_path)
        if self.exe_sha256 != ORETUBAR_SHA256:
            raise InputError(
                "ORETUBAR.EXE sha256 mismatch: %s (expected %s)"
                % (self.exe_sha256, ORETUBAR_SHA256)
            )

        import pe_min
        import lucifen_vm_micro
        import lucifen_cdecl_probe

        self.pe_min = pe_min
        self.vm_micro = lucifen_vm_micro
        self.probe = lucifen_cdecl_probe

        self.pe = pe_min.PE(str(exe_path))
        self.pe_image = bytes(getattr(self.pe, "data"))

        # lucifen_vm_micro.map_pe(pe) takes exactly one argument and returns an
        # already-mapped Uc; it also maps the guest name window
        # [0x01000000,0x01100000) and the cdecl stack [0x02000000,0x02010000).
        image_base = int(self.pe.image_base)
        image_span = (int(self.pe.size_image) + 0xFFF) & ~0xFFF
        if image_span <= 0:
            raise InputError("PE size_image is not a positive mapped span")
        self.pe_ranges = [(image_base, image_base + image_span)]
        self.pe_digest_method = "guest-image-range"

        self.uc = self.vm_micro.map_pe(self.pe)
        self._mapped = [
            (image_base, image_base + image_span),
            (PE_NAME_BASE, PE_NAME_END),
            (CDECL_STACK_BASE, CDECL_STACK_END),
        ]
        self._reject_layout_collisions()

        self._table_base = TABLE_BASE
        self._table_span = 0
        self._table_len = 0
        self._table_sha = None
        self._foreign = []
        # The original lookup is read-only except for the cdecl stack window.
        self._writable = list(NATIVE_WRITABLE)
        self._install_write_guard()

    # -- construction ------------------------------------------------------





    def _reject_layout_collisions(self):
        image_low, image_high = self.pe_ranges[0]
        for base in (PE_NAME_BASE, CDECL_STACK_BASE, TABLE_BASE):
            if image_low <= base < image_high:
                raise InputError(
                    "guest region 0x%08X collides with PE guest image "
                    "[0x%08X,0x%08X); adjust the module constants"
                    % (base, image_low, image_high)
                )
        if NAME_BASE < PE_NAME_BASE or NAME_BASE + NAME_SPAN > PE_NAME_END:
            raise InputError(
                "name buffer 0x%08X..0x%08X is outside the mapped name window "
                "[0x%08X,0x%08X)"
                % (NAME_BASE, NAME_BASE + NAME_SPAN, PE_NAME_BASE, PE_NAME_END)
            )



    # -- write guard -------------------------------------------------------

    def _install_write_guard(self):
        import unicorn

        self.uc.hook_add(unicorn.UC_HOOK_MEM_WRITE, self._on_write)

    def _on_write(self, uc, access, address, size, value, user):
        addr = int(address) & U32
        end = addr + int(size)
        if end <= addr:
            self._record_foreign_write(addr, int(size))
            return
        for low, high in self._writable:
            if low <= addr and end <= high:
                return
        self._record_foreign_write(addr, int(size))

    def _record_foreign_write(self, addr, size):
        # Keep the first evidence of each forbidden write; the caller treats
        # any recorded write as a hard failure, not as a recoverable warning.
        if len(self._foreign) < 64:
            self._foreign.append([addr, size])

    # -- table -------------------------------------------------------------

    def map_table(self, blob):
        self.unmap_table()
        blob = bytes(blob)
        if not blob:
            raise InputError("refusing to map an empty table")
        size = (len(blob) + 0xFFF) & ~0xFFF
        image_low, image_high = self.pe_ranges[0]
        if TABLE_BASE < image_high and TABLE_BASE + size > image_low:
            raise InputError(
                "table 0x%08X..0x%08X overlaps PE guest image [0x%08X,0x%08X)"
                % (TABLE_BASE, TABLE_BASE + size, image_low, image_high)
            )
        self.uc.mem_map(TABLE_BASE, size)
        self.uc.mem_write(TABLE_BASE, blob)
        pad = size - len(blob)
        if pad:
            self.uc.mem_write(TABLE_BASE + len(blob), b"\x00" * pad)
        self._table_base = TABLE_BASE
        self._table_span = size
        self._table_len = len(blob)
        self._table_sha = hashlib.sha256(blob).hexdigest()
        return TABLE_BASE

    def table_digest(self):
        if not self._table_span:
            raise VerificationError("table digest requested before map_table")
        data = bytes(self.uc.mem_read(self._table_base, self._table_len))
        return hashlib.sha256(data).hexdigest()

    def unmap_table(self):
        if not self._table_span:
            return
        self.uc.mem_unmap(self._table_base, self._table_span)
        self._table_span = 0
        self._table_len = 0
        self._table_sha = None

    # -- invocation --------------------------------------------------------

    def _invoke(self, address, args):
        fn = getattr(self.probe, "invoke_cdecl", None)
        if not callable(fn):
            raise InputError("lucifen_cdecl_probe.invoke_cdecl is unavailable")
        # invoke_cdecl(uc, address, args, count=..., timeout=...) owns
        # ESP=0x02008000 and the 0x0200F000 sentinel and verifies that EIP and
        # ESP returned exactly; no local CPU reset is needed.
        return fn(self.uc, address, list(args), count=LPK_TRIE_ENTRY_BUDGET, timeout=0)

    def lookup(self, trie_addr, mode01, raw):
        """Run one original-x86 trie lookup and return its verification bundle.

        The 256-byte name window is compared byte-for-byte after the call and
        the write hook records any write outside the cdecl stack window.  The
        table and PE image are not re-hashed per case; that is done once per
        archive at entry and exit in the caller.
        """
        raw = bytes(raw)
        if len(raw) >= NAME_SPAN:
            raise InputError("case name too long for the 256-byte name buffer")
        if b"\x00" in raw:
            raise InputError("case name contains an embedded NUL")
        buffer = bytearray(bytes([NAME_GUARD]) * NAME_SPAN)
        buffer[0:len(raw)] = raw
        buffer[len(raw)] = 0
        expected_buffer = bytes(buffer)
        self.uc.mem_write(NAME_BASE, expected_buffer)
        self._foreign = []
        result = self._invoke(
            LPK_TRIE_ENTRY, [trie_addr & U32, mode01 & U32, NAME_BASE, 0]
        )
        after = bytes(self.uc.mem_read(NAME_BASE, NAME_SPAN))
        return {
            "result": int(result) & U32,
            "name_unchanged": after == expected_buffer,
            "foreign_writes": [list(item) for item in self._foreign],
        }

    def pe_digest(self):
        if not self.pe_ranges:
            raise VerificationError("PE guest image ranges are unavailable")
        digest = hashlib.sha256()
        total = 0
        for low, high in self.pe_ranges:
            total += high - low
            if total > PE_DIGEST_MAX:
                raise VerificationError(
                    "PE guest image exceeds the %d-byte digest budget" % PE_DIGEST_MAX
                )
            digest.update(bytes(self.uc.mem_read(low, high - low)))
        return digest.hexdigest()

    def close(self):
        self.unmap_table()
        for base, end in self._mapped:
            self.uc.mem_unmap(base, end - base)
        self._mapped = []
        self._writable = []


# ---------------------------------------------------------------------------
# archive index reading (reuses lpk_media decrypt_table / traverse_index)
# ---------------------------------------------------------------------------


def read_archive_index(lpk_media, archive_path):
    lp = lpk_media.load(str(archive_path))
    try:
        mm = lp["mm"]
        k2 = lp["k2"]
        flags = lp["flags"]
        cnt = lp["cnt"]
        ents = lp.get("ents")
        ents_len = len(ents) if hasattr(ents, "__len__") else None

        header = bytes(mm[0:8])
        raw_size = struct.unpack_from("<I", mm, 4)[0] ^ (k2 & U32)
        index_size = raw_size & 0xFFFFFF
        if flags & lpk_media.X.ALIGNED_OFFSET:
            index_size = (index_size << 11) - 8
        if index_size <= 0:
            raise VerificationError("%s: empty encrypted index" % archive_path.name)

        encrypted = bytes(mm[8:8 + index_size])
        table = bytearray(encrypted)
        lpk_media.X.decrypt_table(table, k2, lpk_media.X.ROTATE_PATTERN)
        table = bytes(table)
    finally:
        close_quietly(lp.get("mm"))
        close_quietly(lp.get("f"))

    plen = table[4]
    mode = table[5 + plen]
    trie_start = 10 + plen
    trie_bytes = struct.unpack_from("<I", table, 6 + plen)[0]
    entry_start = trie_start + trie_bytes
    entry_bytes = 13 if (flags & lpk_media.X.IS_COMPRESSED) else 9

    entries = lpk_media.X.traverse_index(
        table, trie_start, 4 if mode else 2, entry_start, entry_bytes
    )
    if len(entries) != cnt:
        raise VerificationError(
            "%s: traverse_index returned %d entries, lp cnt is %d"
            % (archive_path.name, len(entries), cnt)
        )

    expecteds = []
    names = []
    for item in entries:
        offset = int(item[0]) & U32
        name = item[1]
        if offset < entry_start:
            raise VerificationError(
                "%s: record offset 0x%08X below entry_start 0x%08X"
                % (archive_path.name, offset, entry_start)
            )
        delta = offset - entry_start
        if delta % entry_bytes:
            raise VerificationError(
                "%s: record offset 0x%08X is not %d-aligned"
                % (archive_path.name, offset, entry_bytes)
            )
        index = delta // entry_bytes
        if index >= cnt:
            raise VerificationError(
                "%s: derived index %d out of range (cnt=%d)"
                % (archive_path.name, index, cnt)
            )
        if not isinstance(name, str):
            raise VerificationError(
                "%s: entry name is not a string (got %r)" % (archive_path.name, type(name))
            )
        raw = name.encode("cp932")
        if len(raw) >= 255 or b"\x00" in raw:
            raise VerificationError(
                "%s: entry name cannot be represented as a bounded cp932 C string"
                % archive_path.name
            )
        expecteds.append(index)
        names.append(raw)

    covered = set(expecteds)
    if len(covered) != cnt:
        raise VerificationError(
            "%s: derived entry indices cover %d of %d slots"
            % (archive_path.name, len(covered), cnt)
        )

    name_text = {name.decode("cp932", "replace") for name in names}
    for raw in MISSING_NAMES:
        text = raw.decode("cp932")
        if text in name_text:
            raise VerificationError(
                "%s: probe name is already present in the index: %r"
                % (archive_path.name, text)
            )

    cases = [(names[i], expecteds[i]) for i in range(cnt)]
    for raw in MISSING_NAMES:
        cases.append((raw, U32))

    return {
        "archive": archive_path.name,
        "archive_path": archive_path,
        "source_bytes": archive_path.stat().st_size,
        "header_hex": header.hex(),
        "index_offset": 8,
        "index_size": index_size,
        "encrypted_index_sha256": hashlib.sha256(encrypted).hexdigest(),
        "decrypted_table_sha256": hashlib.sha256(table).hexdigest(),
        "decrypted_table_len": len(table),
        "table": table,
        "trie_start": trie_start,
        "trie_bytes": trie_bytes,
        "entry_start": entry_start,
        "entry_bytes": entry_bytes,
        "mode_raw": mode,
        "cnt": cnt,
        "lpk_ents_len": ents_len,
        "cases": cases,
    }


# ---------------------------------------------------------------------------
# TJS2 emission (numeric input only; never raw text or original file names)
# ---------------------------------------------------------------------------


def emit_parts(directory, prefix, statements):
    parts = []
    buffer = []
    size = 0
    for statement in statements:
        cost = len(statement.encode("utf-8")) + 1
        if buffer and size + cost > TJS_PART_LIMIT:
            parts.append(buffer)
            buffer = []
            size = 0
        buffer.append(statement)
        size += cost
    if buffer or not parts:
        parts.append(buffer)
    paths = []
    for index, chunk in enumerate(parts):
        path = directory / ("%s-%04d.tjs" % (prefix, index))
        path.write_text("\n".join(chunk) + "\n", encoding="utf-8", newline="\n")
        paths.append(path.name)
    return paths


def emit_archive_inputs(sidecar_dir, record):
    sidecar_dir.mkdir(parents=True, exist_ok=True)
    table = record["table"]

    head = [
        "var RLPKBulkTableWords = [];",
        "var RLPKBulkTableLength = %d;" % len(table),
        "var RLPKBulkTrieStart = %d;" % record["trie_start"],
        "var RLPKBulkMode = %d;" % record["mode_raw"],
    ]
    (sidecar_dir / "table-head.tjs").write_text(
        "\n".join(head) + "\n", encoding="utf-8", newline="\n"
    )

    word_statements = []
    for i in range(0, len(table), 4):
        word = int.from_bytes(table[i:i + 4].ljust(4, b"\x00"), "little")
        word_statements.append("RLPKBulkTableWords[%d]=%d;" % (i // 4, word))
    table_parts = emit_parts(sidecar_dir, "table-part", word_statements)
    return ["table-head.tjs"] + table_parts


def emit_chunk_inputs(sidecar_dir, chunk_index, cases):
    chunk_dir = sidecar_dir / ("chunk-%04d" % chunk_index)
    chunk_dir.mkdir(parents=True, exist_ok=True)
    (chunk_dir / "cases-head.tjs").write_text(
        "var RLPKBulkCases = [];\n", encoding="utf-8", newline="\n"
    )
    statements = []
    for index, (raw, expected) in enumerate(cases):
        numbers = ",".join(str(byte) for byte in raw)
        statements.append(
            "RLPKBulkCases[%d]=[[%s],%d];" % (index, numbers, expected & U32)
        )
    parts = emit_parts(chunk_dir, "cases-part", statements)
    names = ["cases-head.tjs"] + parts
    return chunk_dir, names


# ---------------------------------------------------------------------------
# target process
# ---------------------------------------------------------------------------


def run_job(context, job):
    root = context["root"]
    run_dir = context["run_dir"]
    sidecar_root = run_dir / "sidecars"
    sdk_path = context["sdk_path"]
    fixture_path = context["fixture_path"]
    sdk_sha = context["sdk_sha"]
    fixture_sha = context["fixture_sha"]

    key = job["key"]
    job_dir = run_dir / "jobs" / key
    game = job_dir / "game"
    save = job_dir / "savedata"
    evidence = job_dir / "evidence"
    for path in (game, save, evidence):
        path.mkdir(parents=True, exist_ok=True)

    nonce = uuid.uuid4().hex
    verdict = {
        "schema": "r_lpk_bulk_verify/job/1",
        "key": key,
        "nonce": nonce,
        "archive": job["archive"],
        "chunk": job["chunk"],
        "bits": job["bits"],
        "cases": job["cases"],
        "job_dir": rel_posix(job_dir, root),
        "start_ns": None,
        "passed": False,
        "full_game_fidelity_proven": False,
        "sources": [],
        "notes": [],
    }

    try:
        provenance = []
        for name, src, expected_sha in (
            ("r_lpk_entry.tjs", sdk_path, sdk_sha),
            ("r_lpk_bulk_fixture.tjs", fixture_path, fixture_sha),
        ):
            destination = game / name
            shutil.copyfile(src, destination)
            copied_sha = sha256_file(destination)
            if copied_sha != expected_sha:
                raise VerificationError("copy mismatch for %s" % name)
            provenance.append(
                {
                    "name": name,
                    "source": rel_posix(src, root),
                    "source_sha256": expected_sha,
                    "sha256": copied_sha,
                }
            )
        verdict["sources"] = provenance

        side = sidecar_root / job["slug"]
        for name in job["table_files"]:
            shutil.copyfile(side / name, game / name)
        for name in job["case_files"]:
            shutil.copyfile(side / ("chunk-%04d" % job["chunk"]) / name, game / name)

        lines = [
            "Debug.startLogToFile();",
            "try {",
            'Debug.message("RLPK_BULK_BEGIN %s %d");' % (nonce, job["cases"]),
        ]
        for name in ["r_lpk_entry.tjs", "r_lpk_bulk_fixture.tjs"]:
            lines.append('Scripts.execStorage("%s");' % name)
        for name in job["table_files"]:
            lines.append('Scripts.execStorage("%s");' % name)
        for name in job["case_files"]:
            lines.append('Scripts.execStorage("%s");' % name)
        lines.append("RLPKBulkReset();")
        lines.append(
            "RLPKBulkRun(RLPKBulkTableWords, RLPKBulkTableLength, "
            "RLPKBulkTrieStart, RLPKBulkMode, RLPKBulkCases);"
        )
        lines.append(
            'if (RLPKBulkCaseCount != %d) throw new global.Exception('
            '"RLPK_BULK_COUNT " + RLPKBulkCaseCount);' % job["cases"]
        )
        lines.append(
            'Debug.message("RLPK_BULK_PASS %s " + RLPKBulkCaseCount);' % nonce
        )
        lines.append("} catch(e) {")
        lines.append(
            'Debug.message("RLPK_BULK_EXCEPTION %s " + '
            '((typeof e == "Object") ? e.message : ("" + e)));' % nonce
        )
        lines.append("}")
        lines.append("System.exit();")
        (game / "startup.tjs").write_text(
            "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
        )

        engine = root.joinpath(*KRRKZ_REL) / ENGINE_FMT.format(bits=job["bits"])
        if not engine.is_file():
            raise InputError("target engine missing: %s" % engine)
        verdict["engine"] = rel_posix(engine, root)
        verdict["engine_sha256"] = sha256_file(engine)

        from performance_runtime import execute

        argv = [
            str(engine),
            str(game),
            "-datapath=" + str(save) + "/",
            "-readencoding=UTF-8",
            "-startup=startup.tjs",
            "-userconf=no",
        ]
        start_ns = time.time_ns()
        verdict["start_ns"] = start_ns
        process = execute(argv, job_dir, EXECUTE_TIMEOUT, evidence)
        verdict["process"] = {
            "returncode": process.get("returncode"),
            "timed_out": bool(process.get("timed_out")),
            "cleanup_ok": bool(process.get("cleanup_ok")),
        }

        log_path = save / "krkr.console.log"
        raw = log_path.read_bytes() if log_path.is_file() else b""
        if raw.startswith(b"\xff\xfe"):
            text = raw.decode("utf-16", errors="replace")
        else:
            text = raw.decode("utf-16-le", errors="replace")
        fresh = log_path.is_file() and log_path.stat().st_mtime_ns >= start_ns
        verdict["console_sha256"] = hashlib.sha256(raw).hexdigest()
        verdict["fresh_log"] = fresh

        pass_line = "RLPK_BULK_PASS %s %d" % (nonce, job["cases"])
        exception_line = "RLPK_BULK_EXCEPTION %s" % nonce
        verdict["log_lines"] = [
            line.strip()
            for line in text.replace("\x00", "").splitlines()
            if "RLPK_BULK_" in line
        ][:8]

        verdict["passed"] = bool(
            process.get("returncode") == 0
            and not process.get("timed_out")
            and process.get("cleanup_ok")
            and fresh
            and pass_line in text
            and exception_line not in text
        )
        if not verdict["passed"]:
            if process.get("timed_out"):
                verdict["notes"].append(
                    "timed out after %ds: lower --chunk-size; no automatic retry"
                    % EXECUTE_TIMEOUT
                )
            if not fresh:
                verdict["notes"].append("console log is not fresh for this run")
            if exception_line in text:
                verdict["notes"].append("target raised RLPK_BULK_EXCEPTION")
            elif pass_line not in text:
                verdict["notes"].append("RLPK_BULK_PASS line missing or count mismatch")
    except Exception as exc:  # noqa: BLE001 - the verdict must always persist
        verdict["passed"] = False
        verdict["error"] = "%s: %s" % (type(exc).__name__, exc)
        verdict["traceback"] = traceback.format_exc()[-4000:]

    out_path = run_dir / "evidence" / (key + ".verdict.json")
    out_path.write_text(
        json.dumps(verdict, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return verdict


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="r_lpk_bulk_verify.py",
        description=(
            "Whole-archive LPK trie lookup conformance "
            "(original x86 0x4F9A20 vs krkrZ TJS2 target)."
        ),
    )
    parser.add_argument(
        "--run-dir",
        required=True,
        help="fresh directory under 临时/ or 子代理工作区/; must not exist",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=DEFAULT_CHUNK,
        help="cases per target process (default %d)" % DEFAULT_CHUNK,
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=DEFAULT_CONCURRENCY,
        help="parallel target processes (default %d)" % DEFAULT_CONCURRENCY,
    )
    parser.add_argument(
        "--bits",
        nargs="+",
        default=["32", "64"],
        help="interpreter architectures, e.g. --bits 32 64 (default: both)",
    )
    parser.add_argument(
        "--fixture",
        default=None,
        help="explicit r_lpk_bulk_fixture.tjs path (workspace-relative or absolute)",
    )
    return parser.parse_args(argv)


def parse_bits(values):
    bits = []
    for item in values:
        for part in str(item).split(","):
            part = part.strip()
            if not part:
                continue
            if part not in ("32", "64"):
                raise InputError("--bits accepts only 32/64, got %r" % part)
            value = int(part)
            if value not in bits:
                bits.append(value)
    if not bits:
        raise InputError("--bits is empty")
    return bits


def resolve_fixture(root, raw):
    if raw is None:
        path = root.joinpath(*DEFAULT_FIXTURE_REL)
    else:
        path = Path(raw)
        if not path.is_absolute():
            path = root / path
    path = path.resolve()
    if not is_inside(path, root):
        raise BoundaryError("--fixture must live inside the workspace: %s" % path)
    if not path.is_file():
        raise InputError("fixture not found: %s" % path)
    return path


def chunked(sequence, size):
    for start in range(0, len(sequence), size):
        yield start // size, sequence[start:start + size]


def main(argv=None):
    started = time.time()
    args = parse_args(sys.argv[1:] if argv is None else argv)

    summary = {
        "schema": "r_lpk_bulk_verify/1",
        "issue": "ISSUE-20261011-02-original-fidelity",
        "tool": "工程/%s/编程组/工具/r_lpk_bulk_verify.py" % PROJECT,
        "scope": (
            "LPK trie lookup only; not archive decompression, not story "
            "playback, not a complete game run"
        ),
        "passed": False,
        "chunk_size": args.chunk_size,
        "concurrency": args.concurrency,
        "bits": [],
        "expected_cases_total": EXPECTED_CASES,
        "native_x86_only": True,
        "target_arch_note": (
            "only the original native side is x86; 32/64 are target "
            "interpreter architectures"
        ),
        "run_dir": None,
        "archives": [],
        "native": {"cases": 0, "passed": False, "failures": []},
        "target": {
            "jobs": 0,
            "jobs_passed": 0,
            "cases_by_bits": {},
            "failures": [],
        },
        "failures": [],
        "notes": [],
        "started_unix": int(started),
        "finished_unix": 0,
        "elapsed_s": 0.0,
    }

    run_dir = None
    try:
        if args.chunk_size <= 0:
            raise InputError("--chunk-size must be a positive integer")
        if args.concurrency <= 0:
            raise InputError("--concurrency must be a positive integer")
        bits = parse_bits(args.bits)
        summary["bits"] = bits

        root = resolve_workspace()
        run_dir = prepare_run_dir(root, args.run_dir)
        summary["run_dir"] = rel_posix(run_dir, root)
        tool_path = Path(__file__).resolve()
        summary["tool_path"] = rel_posix(tool_path, root)
        summary["tool_sha256"] = sha256_file(tool_path)
        log("run-dir: %s" % summary["run_dir"])

        bootstrap_paths(root)

        fixture_path = resolve_fixture(root, args.fixture)
        sdk_path = root.joinpath(*SDK_REL)
        if not sdk_path.is_file():
            raise InputError("target SDK not found: %s" % sdk_path)
        sdk_sha = sha256_file(sdk_path)
        fixture_sha = sha256_file(fixture_path)
        summary["sdk"] = {"path": rel_posix(sdk_path, root), "sha256": sdk_sha}
        summary["fixture"] = {
            "path": rel_posix(fixture_path, root),
            "sha256": fixture_sha,
        }

        import lpk_media

        setup_dir = root.joinpath(*SETUP_REL)
        if not setup_dir.is_dir():
            raise InputError("backup SET_UP directory missing: %s" % setup_dir)
        archive_paths = sorted(setup_dir.glob("*.LPK"))
        if len(archive_paths) != EXPECTED_ARCHIVES:
            raise InputError(
                "expected %d *.LPK under %s, found %d"
                % (EXPECTED_ARCHIVES, setup_dir, len(archive_paths))
            )

        log("reading indexes ...")
        records = []
        for path in archive_paths:
            record = read_archive_index(lpk_media, path)
            records.append(record)
            log(
                "  %s cnt=%d mode=%d table=%dB"
                % (record["archive"], record["cnt"], record["mode_raw"], record["decrypted_table_len"])
            )

        total_entries = sum(record["cnt"] for record in records)
        if total_entries != EXPECTED_ENTRIES:
            raise InputError(
                "local R library does not match the expected baseline: "
                "%d entries across %d archives (expected %d across %d)"
                % (total_entries, len(records), EXPECTED_ENTRIES, EXPECTED_ARCHIVES)
            )
        total_cases = sum(len(record["cases"]) for record in records)
        if total_cases != EXPECTED_CASES:
            raise InputError(
                "case total %d does not match expected %d" % (total_cases, EXPECTED_CASES)
            )

        for record in records:
            native_dir = run_dir / "native"
            native_dir.mkdir(parents=True, exist_ok=True)
            (native_dir / (slug(record["archive"]) + ".index.json")).write_text(
                json.dumps(
                    {
                        "archive": record["archive"],
                        "source_bytes": record["source_bytes"],
                        "header_hex": record["header_hex"],
                        "index_offset": record["index_offset"],
                        "index_size": record["index_size"],
                        "encrypted_index_sha256": record["encrypted_index_sha256"],
                        "decrypted_table_sha256": record["decrypted_table_sha256"],
                        "decrypted_table_len": record["decrypted_table_len"],
                        "trie_start": record["trie_start"],
                        "trie_bytes": record["trie_bytes"],
                        "entry_start": record["entry_start"],
                        "entry_bytes": record["entry_bytes"],
                        "mode_raw": record["mode_raw"],
                        "cnt": record["cnt"],
                        "lpk_ents_len": record["lpk_ents_len"],
                        "cases_total": len(record["cases"]),
                        "missing_cases": len(MISSING_NAMES),
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )

        # ---------------- original x86 oracle ----------------
        log("original x86 oracle ...")
        host = NativeHost(root)
        summary["native"]["pe_source"] = {
            "path": rel_posix(host.exe_path, root),
            "sha256": host.exe_sha256,
        }
        summary["notes"].append("pe_digest_method=%s" % host.pe_digest_method)
        native_entry_digest = host.pe_digest()
        summary["native"]["pe_image_sha256_at_entry"] = native_entry_digest

        native_failures = []
        native_cases = 0
        try:
            for record in records:
                archive = record["archive"]
                table = record["table"]
                host.map_table(table)
                table_sha_start = host.table_digest()
                image_sha_start = host.pe_digest()
                if table_sha_start != record["decrypted_table_sha256"]:
                    native_failures.append(
                        {
                            "archive": archive,
                            "case": -1,
                            "problems": ["mapped table does not match decrypted table SHA"],
                        }
                    )
                    host.unmap_table()
                    continue
                if image_sha_start != native_entry_digest:
                    native_failures.append(
                        {
                            "archive": archive,
                            "case": -1,
                            "problems": ["PE guest image changed before this archive"],
                        }
                    )
                    host.unmap_table()
                    continue
                trie_addr = TABLE_BASE + record["trie_start"]
                mode01 = 1 if record["mode_raw"] else 0
                archive_failures = 0
                for index, (raw, expected) in enumerate(record["cases"]):
                    outcome = host.lookup(trie_addr, mode01, raw)
                    native_cases += 1
                    bad = []
                    if outcome["result"] != (expected & U32):
                        bad.append(
                            "result=0x%08X expected=0x%08X"
                            % (outcome["result"], expected & U32)
                        )
                    if not outcome["name_unchanged"]:
                        bad.append("name buffer mutated")
                    if outcome["foreign_writes"]:
                        bad.append("forbidden writes %r" % outcome["foreign_writes"][:4])
                    if bad:
                        archive_failures += 1
                        if len(native_failures) < 200:
                            native_failures.append(
                                {
                                    "archive": archive,
                                    "case": index,
                                    "expected": expected & U32,
                                    "problems": bad,
                                }
                            )
                table_sha_end = host.table_digest()
                image_sha_end = host.pe_digest()
                if table_sha_start != table_sha_end:
                    native_failures.append(
                        {
                            "archive": archive,
                            "case": -1,
                            "problems": ["guest table changed during this archive"],
                        }
                    )
                if image_sha_start != image_sha_end:
                    native_failures.append(
                        {
                            "archive": archive,
                            "case": -1,
                            "problems": ["PE guest image changed during this archive"],
                        }
                    )
                record["native_table_sha256"] = table_sha_end
                record["native_image_sha256"] = image_sha_end
                host.unmap_table()
                log(
                    "  native %s done (%d cases, %d failures)"
                    % (archive, len(record["cases"]), archive_failures)
                )

            native_exit_digest = host.pe_digest()
            summary["native"]["pe_image_sha256_at_exit"] = native_exit_digest
            if native_exit_digest != native_entry_digest:
                native_failures.append(
                    {"archive": "*", "case": -1, "problems": ["PE guest image changed"]}
                )
        finally:
            host.close()

        summary["native"]["cases"] = native_cases
        summary["native"]["failures"] = native_failures
        summary["native"]["passed"] = not native_failures and native_cases == EXPECTED_CASES

        # ---------------- emit target inputs ----------------
        log("emitting target inputs ...")
        jobs = []
        for record in records:
            archive_slug = slug(record["archive"])
            sidecar_dir = run_dir / "sidecars" / archive_slug
            table_files = emit_archive_inputs(sidecar_dir, record)
            archive_jobs = []
            for chunk_index, chunk in chunked(record["cases"], args.chunk_size):
                _, case_files = emit_chunk_inputs(sidecar_dir, chunk_index, chunk)
                archive_jobs.append(
                    {
                        "slug": archive_slug,
                        "archive": record["archive"],
                        "chunk": chunk_index,
                        "cases": len(chunk),
                        "table_files": list(table_files),
                        "case_files": list(case_files),
                    }
                )
            record["job_count"] = len(archive_jobs)
            record["table"] = None
            summary["archives"].append(
                {
                    "archive": record["archive"],
                    "cnt": record["cnt"],
                    "mode_raw": record["mode_raw"],
                    "trie_start": record["trie_start"],
                    "trie_bytes": record["trie_bytes"],
                    "entry_start": record["entry_start"],
                    "entry_bytes": record["entry_bytes"],
                    "decrypted_table_sha256": record["decrypted_table_sha256"],
                    "encrypted_index_sha256": record["encrypted_index_sha256"],
                    "cases_total": len(record["cases"]),
                    "missing_cases": len(MISSING_NAMES),
                    "chunks": len(archive_jobs),
                    "native_table_sha256": record.get("native_table_sha256"),
                    "native_image_sha256": record.get("native_image_sha256"),
                }
            )
            for job in archive_jobs:
                for bit in bits:
                    concrete = dict(job)
                    concrete["bits"] = bit
                    concrete["key"] = "%s-c%04d-b%d" % (
                        archive_slug,
                        job["chunk"],
                        bit,
                    )
                    jobs.append(concrete)

        # ---------------- target processes ----------------
        log("running %d target jobs (concurrency %d) ..." % (len(jobs), args.concurrency))
        context = {
            "root": root,
            "run_dir": run_dir,
            "sdk_path": sdk_path,
            "fixture_path": fixture_path,
            "sdk_sha": sdk_sha,
            "fixture_sha": fixture_sha,
        }
        verdicts = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            future_map = {pool.submit(run_job, context, job): job for job in jobs}
            for future in concurrent.futures.as_completed(future_map):
                job = future_map[future]
                try:
                    verdict = future.result()
                except Exception as exc:  # noqa: BLE001
                    verdict = {
                        "key": job["key"],
                        "archive": job["archive"],
                        "chunk": job["chunk"],
                        "bits": job["bits"],
                        "cases": job["cases"],
                        "passed": False,
                        "error": "%s: %s" % (type(exc).__name__, exc),
                    }
                verdicts.append(verdict)
                log(
                    "  %s %s (%d cases)"
                    % (verdict["key"], "PASS" if verdict.get("passed") else "FAIL", verdict.get("cases", 0))
                )

        verdicts.sort(key=lambda item: item["key"])

        cases_by_bits = {}
        by_archive_bits = {}
        failures = []
        for verdict in verdicts:
            bit_key = str(verdict["bits"])
            bucket = cases_by_bits.setdefault(
                bit_key, {"jobs": 0, "jobs_passed": 0, "cases": 0, "cases_passed": 0}
            )
            bucket["jobs"] += 1
            bucket["cases"] += verdict.get("cases", 0)
            if verdict.get("passed"):
                bucket["jobs_passed"] += 1
                bucket["cases_passed"] += verdict.get("cases", 0)
            else:
                failures.append(
                    {
                        "key": verdict["key"],
                        "bits": verdict["bits"],
                        "cases": verdict.get("cases"),
                        "error": verdict.get("error"),
                        "notes": verdict.get("notes", []),
                        "console_sha256": verdict.get("console_sha256"),
                    }
                )
            per_archive = by_archive_bits.setdefault(verdict.get("archive", "?"), {})
            archive_bucket = per_archive.setdefault(
                bit_key, {"jobs": 0, "jobs_passed": 0, "cases": 0, "cases_passed": 0}
            )
            archive_bucket["jobs"] += 1
            archive_bucket["cases"] += verdict.get("cases", 0)
            if verdict.get("passed"):
                archive_bucket["jobs_passed"] += 1
                archive_bucket["cases_passed"] += verdict.get("cases", 0)

        summary["target"]["jobs"] = len(verdicts)
        summary["target"]["jobs_passed"] = sum(1 for v in verdicts if v.get("passed"))
        summary["target"]["cases_by_bits"] = cases_by_bits
        summary["target"]["by_archive_bits"] = by_archive_bits
        summary["target"]["failures"] = failures

        expected_cases_by_archive = {
            record["archive"]: len(record["cases"]) for record in records
        }
        complete = True
        if len(by_archive_bits) != len(expected_cases_by_archive):
            complete = False
        for archive, expected in expected_cases_by_archive.items():
            per_archive = by_archive_bits.get(archive, {})
            if len(per_archive) != len(bits):
                complete = False
            for bit in bits:
                archive_bucket = per_archive.get(str(bit))
                if (
                    not archive_bucket
                    or archive_bucket["cases"] != expected
                    or archive_bucket["jobs_passed"] != archive_bucket["jobs"]
                ):
                    complete = False
        for bit_key, bucket in cases_by_bits.items():
            if bucket["cases"] != EXPECTED_CASES or bucket["jobs_passed"] != bucket["jobs"]:
                complete = False
        if len(cases_by_bits) != len(bits):
            complete = False
        summary["target"]["passed"] = bool(complete and not failures)

        summary["failures"] = list(failures)
        for item in native_failures[:20]:
            summary["failures"].append(
                {"kind": "native", "archive": item["archive"], "case": item["case"], "problems": item["problems"]}
            )

        summary["passed"] = bool(
            summary["native"]["passed"]
            and summary["target"]["passed"]
            and not summary["failures"]
        )

    except InputError as exc:
        summary["passed"] = False
        summary["failures"].append({"kind": "input", "detail": str(exc)})
        log("INPUT-ERROR: %s" % exc)
        _write_summary(run_dir, summary, started)
        return EXIT_INPUT
    except VerificationError as exc:
        summary["passed"] = False
        summary["failures"].append({"kind": "verification", "detail": str(exc)})
        log("VERIFICATION-ERROR: %s" % exc)
        _write_summary(run_dir, summary, started)
        return EXIT_FAIL
    except Exception as exc:  # noqa: BLE001
        summary["passed"] = False
        summary["failures"].append(
            {
                "kind": "internal",
                "detail": "%s: %s" % (type(exc).__name__, exc),
                "traceback": traceback.format_exc()[-4000:],
            }
        )
        log("INTERNAL-ERROR: %s" % exc)
        _write_summary(run_dir, summary, started)
        return EXIT_FAIL

    _write_summary(run_dir, summary, started)
    if summary["passed"]:
        log("PASS: native + target complete for %d cases" % EXPECTED_CASES)
        return EXIT_OK
    log("FAIL: see summary.json for details")
    return EXIT_FAIL


def _write_summary(run_dir, summary, started):
    summary["finished_unix"] = int(time.time())
    summary["elapsed_s"] = round(time.time() - started, 3)
    if run_dir is None:
        print(json.dumps({"passed": False, "failures": summary["failures"]}, ensure_ascii=False))
        return
    path = Path(run_dir) / "summary.json"
    path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "passed": summary["passed"],
                "summary": str(path),
                "native_cases": summary["native"]["cases"],
                "target_jobs": summary["target"]["jobs"],
                "target_jobs_passed": summary["target"]["jobs_passed"],
                "cases_by_bits": summary["target"]["cases_by_bits"],
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    sys.exit(main())
