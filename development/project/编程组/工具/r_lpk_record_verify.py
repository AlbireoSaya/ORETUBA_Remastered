#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""r_lpk_record_verify.py — ISSUE-20261011-02 / R LPK 记录层（B）验证 CLI。

覆盖对象
  原 0x4912a0 RLPKSeekEntry / 原 0x4913f0 RLPKOpenByIndex
  目标 工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/R/r_lpk_record.tjs

两条口径（严格分开）
  io   : 小合成用例；逐事件（R/W 宽度·地址·值，F/I 调用）与终态比对。
  bulk : 真实归档 metadata；按块（--chunk-size，默认 512）逐记录比对
         metadata 返回值 / flag / stored / size / offset 的精确字节与守卫字节。

纪律
  * 原 EXE 只在 Unicorn 中执行；不启动、不装载、不改动原件。
  * SetFilePointer 由既有 ReadOnlyFiles + bridge_SetFilePointer 实际只读句柄桥接。
  * 所有输出只写 --run-dir；run-dir 必须全新，且位于 临时/ 或 子代理工作区/ 下。
  * 路径守卫引用 .codex/agents/run-editor-easy.py 的 workspace_path。
  * 只用性能运行时 performance_runtime.execute(argv, cwd, 60, evidence) 起进程。
"""

import argparse
import hashlib
import importlib.util
import json
import os
import stat
import struct
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# --------------------------------------------------------------------- 常量

FILE_PATH = Path(__file__).resolve()
PROG_ROOT = FILE_PATH.parent.parent                 # .../<作品>/编程组
TOOLS_DIR = PROG_ROOT / "工具"
REVERSE_DIR = PROG_ROOT / "逆向引擎"
WORKSPACE_DEFAULT = FILE_PATH.parents[4]

for _extra_path in (REVERSE_DIR, TOOLS_DIR, WORKSPACE_DEFAULT / "工具" / "unicorn-2.1.4-py314"):
    if _extra_path.is_dir() and str(_extra_path) not in sys.path:
        sys.path.insert(0, str(_extra_path))

ORIGINAL_EXE_SHA256 = "b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33"
ORIGINAL_EXE_DEFAULT = (WORKSPACE_DEFAULT / "备份" / "我们没有翅膀R-安装介质"
                        / "SET_UP" / "ORETUBAR.EXE")
MODULE_TJS_DEFAULT = PROG_ROOT / "原作忠实层" / "R" / "r_lpk_record.tjs"
FIXTURE_TJS_DEFAULT = (PROG_ROOT / "演出链路" / "R_TJSLPK解码与完整读取证据_20261018"
                       / "fixtures" / "r_lpk_record_fixture.tjs")

# 客体布局：必须与 r_lpk_record_fixture.tjs 常量一致
W_LO = 0x1000000
W_HI = 0x1100000
OBJ = 0x1002000
CACHE = 0x1004000
ENT = 0x1008000
ENT_STRIDE = 0x20
TABLE = 0x100A000
VTABLE = 0x1005000
OUT_FLAG = 0x1006000
OUT_STORED = 0x1006010
OUT_SIZE = 0x1006020
OUT_OFF = 0x1006030
STUB_SEEK = 0x1001000
STUB_VT = 0x1007020
IAT_ADDR = 0x518244
GUARD = 0xA5

SEEK_FN = 0x4912A0
OPEN_FN = 0x4913F0
READ_FN = 0x491430

HANDLE_TOKEN = 0x60000000          # ReadOnlyFiles 首个 open 的 token（实际值运行时读取）
ALLOC_CB = 0x51
OUT_SLOTS = 0x1006800
PROGRESS_CB = 0x1006810
PROGRESS_CTX = 0x1006820

STACK_ESP0 = 0x2008000
SENTINEL = 0x200F000
EXTRA_STACK_LO = 0x1FE0000
EXTRA_STACK_HI = 0x2000000

ENGINE_TIMEOUT = 60
EXPECT_TIERS_DEFAULT = 8
EXPECT_RECORDS_DEFAULT = 24607
MAX_CHUNK = 2048  # (ENT - CACHE) // 8; CLI default remains 512
CELLS = ((OUT_FLAG, 1), (OUT_STORED, 4), (OUT_SIZE, 4), (OUT_OFF, 4))


# --------------------------------------------------------------------- 基础设施

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_module(path, name):
    path = Path(path)
    if not path.is_file():
        raise RuntimeError("missing helper: " + str(path))
    # 辅助模块按文件路径加载不会自带导入上下文：必须把其所在目录补进 sys.path，
    # 否则 工具/ 之外的辅助模块（逆向引擎/pe_min.py、逆向引擎/lpk_media.py）
    # 无法导入同目录兄弟模块。只追加、不插到前面，避免遮蔽既有解析顺序。
    helper_dir = str(path.parent)
    if helper_dir not in sys.path:
        sys.path.append(helper_dir)
    spec = importlib.util.spec_from_file_location("rlpkrecord_" + name, str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def find_workspace():
    for parent in [FILE_PATH.parent] + list(FILE_PATH.parents):
        if (parent / "AGENTS.md").is_file() and (parent / "Galgame.md").is_file():
            return parent
    raise RuntimeError("workspace root (AGENTS.md + Galgame.md) not found above " + str(FILE_PATH))


def load_workspace_guard(ws):
    path = ws / ".codex" / "agents" / "run-editor-easy.py"
    module = load_module(path, "guard")
    if not hasattr(module, "workspace_path"):
        raise RuntimeError("run-editor-easy.py exposes no workspace_path")
    return module.workspace_path


def no_reparse(path):
    p = Path(os.path.abspath(str(path)))
    for ancestor in [p] + list(p.parents):
        try:
            s = ancestor.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 0x400:
            raise ValueError("reparse/symlink ancestor rejected: " + str(ancestor))
    return p


def validate_run_dir(ws, value):
    guard = load_workspace_guard(ws)
    target = Path(os.path.abspath(str(value)))
    guard(str(target), file=False)                      # 新目标允许尚不存在；目录内/reparse/已存在另行判
    resolved = no_reparse(target)
    if not (resolved == ws or ws in resolved.parents):
        raise ValueError("run-dir must live inside the workspace: " + str(resolved))
    rel = resolved.relative_to(ws)
    if rel.parts[0] not in ("子代理工作区", "临时"):
        raise ValueError("run-dir must be a fresh directory under 临时/ or 子代理工作区/")
    for part in rel.parts:
        if part.casefold() in ("原版", "备份", "成品", ".git"):
            raise ValueError("protected run-dir path: " + str(rel))
    if resolved.exists():
        raise ValueError("run-dir already exists; choose a fresh directory: " + str(resolved))
    return resolved


def u32(value):
    return value & 0xFFFFFFFF


# ---------------------------------------------------------------- io 用例表

def _fill(addr, count, byte):
    return [u32(addr), 0, byte & 0xFF, count]


def _b(addr, value):
    return [u32(addr), 1, value & 0xFF, 0]


def _d(addr, value):
    if isinstance(value, str):
        if value != "HANDLE":
            raise ValueError("unsupported dword literal: %r" % (value,))
        return [u32(addr), 4, value, 0]
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("unsupported dword literal: %r" % (value,))
    return [u32(addr), 4, u32(value), 0]


def _guards():
    out = []
    for cell, size in CELLS:
        out.append(_fill(cell - 4, size + 8, GUARD))
    return out


def _cache_env(idx, flag, stored, size, off, f0c=0, f0f=0):
    mem = _guards()
    mem += [_d(OBJ + 0x38, CACHE), _d(OBJ + 8, "HANDLE"), _b(OBJ + 0xc, f0c),
            _b(OBJ + 0xf, f0f), _d(OBJ + 0x2c, 0)]
    slot = u32(CACHE + idx * 8)
    mem += [_d(slot, 0), _d(slot + 4, ENT)]
    mem += [_b(ENT + 0x1D, flag), _d(ENT + 4, stored), _d(ENT + 8, size), _d(ENT + 0x14, off)]
    return mem


def _table_env(rec, tbl_off, f0c=0, f0f=0):
    mem = _guards()
    mem += [_d(OBJ + 0x38, 0), _d(OBJ + 8, "HANDLE"), _b(OBJ + 0xc, f0c),
            _b(OBJ + 0xf, f0f), _d(OBJ + 0x2c, TABLE)]
    for i, byte in enumerate(rec):
        mem.append(_b(TABLE + tbl_off + i, byte))
    return mem


def _open_env(vtslot=STUB_VT):
    return _guards() + [_d(OBJ, VTABLE), _d(VTABLE + 4, vtslot)]


def _dword(value):
    if isinstance(value, str):
        if value != "HANDLE":
            raise ValueError("unsupported dword literal: %r" % (value,))
        return value
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("unsupported dword literal: %r" % (value,))
    return u32(value)


def build_io_cases():
    """io 用例表（单一真源；生成 TJS 前言的也是这份）。"""
    cases = []
    ptrs_all = [OUT_FLAG, OUT_STORED, OUT_SIZE, OUT_OFF]

    # ---------------- RLPKSeekEntry / cache 路径 ----------------
    cases.append(dict(id="seek_cache_basic", stage="seek", idx=3, obj=OBJ,
                      ptrs=ptrs_all, fremode="echo",
                      mem=_cache_env(3, 0x44, 0x1234, 0x100, 0x2000),
                      expect=dict(ret=0, fault="none", flag=0x44, stored=0x1234,
                                  size=0x100, off=0x2000)))
    cases.append(dict(id="seek_cache_index5", stage="seek", idx=5, obj=OBJ,
                      ptrs=ptrs_all, fremode="echo",
                      mem=_cache_env(5, 0x01, 0xDEADBEEF, 0x2000, 0x1000),
                      expect=dict(ret=0, fault="none", flag=0x01, stored=0xDEADBEEF,
                                  size=0x2000, off=0x1000)))
    cases.append(dict(id="seek_cache_seekfail", stage="seek", idx=0, obj=OBJ,
                      ptrs=ptrs_all, fremode="echo",
                      mem=_cache_env(0, 0x44, 0x1234, 0x100, 0x80000000),
                      expect=dict(ret=6, fault="none", flag=0x44, stored=0x1234,
                                  size=0x100, off=None)))
    cases.append(dict(id="seek_cache_lowbyte", stage="seek", idx=0, obj=OBJ,
                      ptrs=ptrs_all, fremode="echo",
                      mem=_cache_env(0, 0x7F, 0x11, 0x22, 0x33),
                      expect=dict(ret=0, fault="none", flag=0x7F, stored=0x11,
                                  size=0x22, off=0x33)))
    cases.append(dict(id="seek_cache_offnull", stage="seek", idx=0, obj=OBJ,
                      ptrs=[OUT_FLAG, OUT_STORED, OUT_SIZE, 0], fremode="echo",
                      mem=_cache_env(0, 0x44, 0x1234, 0x100, 0x2000),
                      expect=dict(ret=0, fault="none", flag=0x44, stored=0x1234,
                                  size=0x100, off=None)))
    cases.append(dict(id="seek_cache_noshift", stage="seek", idx=0, obj=OBJ,
                      ptrs=ptrs_all, fremode="echo",
                      mem=_cache_env(0, 0x44, 0x1234, 0x100, 0x00200001, f0c=1, f0f=1),
                      expect=dict(ret=0, fault="none", flag=0x44, stored=0x1234,
                                  size=0x100, off=0x00200001)))
    cases.append(dict(id="seek_cache_alias_flagout_slot", stage="seek", idx=0, obj=OBJ,
                      ptrs=[u32(CACHE + 4), OUT_STORED, OUT_SIZE, OUT_OFF], fremode="echo",
                      mem=_cache_env(0, 0x44, 0x1234, 0x100, 0x2000),
                      expect=dict(ret=0, fault="none", flag=None, stored=0x1234,
                                  size=0x100, off=0x2000,
                                  points=[[u32(CACHE + 4), 4, 0x01008044]])))
    cases.append(dict(id="seek_cache_alias_sizeout_ent4", stage="seek", idx=0, obj=OBJ,
                      ptrs=[OUT_FLAG, OUT_STORED, u32(ENT + 4), OUT_OFF], fremode="echo",
                      mem=_cache_env(0, 0x44, 0x1234, 0x100, 0x2000),
                      expect=dict(ret=0, fault="none", flag=0x44, stored=0x1234,
                                  size=None, off=0x2000,
                                  points=[[u32(ENT + 4), 4, 0x100]])))
    cases.append(dict(id="seek_cache_idx_wrap_mem", stage="seek", idx=0xFFFFFFFF, obj=OBJ,
                      ptrs=ptrs_all, fremode="echo",
                      mem=_cache_env(0, 0x44, 0x1234, 0x100, 0x2000),
                      expect=dict(ret=None, fault="mem")))

    # ---------------- RLPKSeekEntry / 表路径 ----------------
    rec9 = [0x22, 0x00, 0x40, 0x00, 0x00, 0x34, 0x12, 0x00, 0x00]
    cases.append(dict(id="seek_table_9byte", stage="seek", idx=2, obj=OBJ,
                      ptrs=ptrs_all, fremode="echo",
                      mem=_table_env(rec9, 2 * 9, f0c=0, f0f=0),
                      expect=dict(ret=0, fault="none", flag=0x22, stored=0x1234,
                                  size=0x1234, off=0x4000)))
    rec9b = [0x33, 0x01, 0x00, 0x00, 0x00, 0x99, 0x88, 0x00, 0x00]
    cases.append(dict(id="seek_table_idx7_9byte", stage="seek", idx=7, obj=OBJ,
                      ptrs=ptrs_all, fremode="echo",
                      mem=_table_env(rec9b, 7 * 9, f0c=0, f0f=0),
                      expect=dict(ret=0, fault="none", flag=0x33, stored=0x8899,
                                  size=0x8899, off=0x00000001)))
    rec13 = [0x44, 0x00, 0x80, 0x00, 0x00, 0x78, 0x56, 0x00, 0x00, 0x00, 0xC0, 0x00, 0x00]
    cases.append(dict(id="seek_table_13byte_off9", stage="seek", idx=1, obj=OBJ,
                      ptrs=ptrs_all, fremode="echo",
                      mem=_table_env(rec13, 1 * 13, f0c=0, f0f=1),
                      expect=dict(ret=0, fault="none", flag=0x44, stored=0x5678,
                                  size=0xC000, off=0x8000)))
    rec13z = [0x44, 0x00, 0x80, 0x00, 0x00, 0x78, 0x56, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]
    cases.append(dict(id="seek_table_13byte_zero_normalize", stage="seek", idx=1, obj=OBJ,
                      ptrs=ptrs_all, fremode="echo",
                      mem=_table_env(rec13z, 1 * 13, f0c=0, f0f=1),
                      expect=dict(ret=0, fault="none", flag=0x44, stored=0x5678,
                                  size=0x5678, off=0x8000)))
    recs11 = [0x44, 0x00, 0x20, 0x00, 0x00, 0x78, 0x56, 0x00, 0x00, 0x11, 0x01, 0x00, 0x00]
    cases.append(dict(id="seek_table_shift11", stage="seek", idx=0, obj=OBJ,
                      ptrs=ptrs_all, fremode="echo",
                      mem=_table_env(recs11, 0, f0c=1, f0f=1),
                      expect=dict(ret=0, fault="none", flag=0x44, stored=0x5678,
                                  size=0x111, off=0x01000000)))
    recw = [0x44, 0x00, 0x00, 0x20, 0x00, 0x78, 0x56, 0x00, 0x00, 0x11, 0x01, 0x00, 0x00]
    cases.append(dict(id="seek_table_shift11_wrap", stage="seek", idx=0, obj=OBJ,
                      ptrs=ptrs_all, fremode="echo",
                      mem=_table_env(recw, 0, f0c=1, f0f=1),
                      expect=dict(ret=0, fault="none", flag=0x44, stored=0x5678,
                                  size=0x111, off=0x0)))
    recf = [0x44, 0x00, 0x00, 0x00, 0x90, 0x78, 0x56, 0x00, 0x00, 0x55, 0x00, 0x00, 0x00]
    cases.append(dict(id="seek_table_seekfail_keeps_transient", stage="seek", idx=0, obj=OBJ,
                      ptrs=ptrs_all, fremode="echo",
                      mem=_table_env(recf, 0, f0c=0, f0f=1),
                      expect=dict(ret=6, fault="none", flag=0x44, stored=0x5678,
                                  size=0x55, off=None)))
    cases.append(dict(id="seek_table_offnull_mem", stage="seek", idx=0, obj=OBJ,
                      ptrs=[OUT_FLAG, OUT_STORED, OUT_SIZE, 0], fremode="echo",
                      mem=_table_env(rec9, 0, f0c=0, f0f=0),
                      expect=dict(ret=0, fault="none", flag=0x22, stored=0x1234,
                                  size=0x1234, off=None)))
    cases.append(dict(id="seek_table_flagnull_mem", stage="seek", idx=0, obj=OBJ,
                      ptrs=[0, OUT_STORED, OUT_SIZE, OUT_OFF], fremode="echo",
                      mem=_table_env(rec9, 0, f0c=0, f0f=0),
                      expect=dict(ret=None, fault="mem")))
    reca = [0x44, 0x00, 0x80, 0x00, 0x00, 0x78, 0x56, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00]
    cases.append(dict(id="seek_table_alias_off_obj0f", stage="seek", idx=0, obj=OBJ,
                      ptrs=[OUT_FLAG, OUT_STORED, OUT_SIZE, u32(OBJ + 0x0F)], fremode="echo",
                      mem=_table_env(reca, 0, f0c=0, f0f=1),
                      expect=dict(ret=0, fault="none", flag=0x44, stored=0x5678,
                                  size=0x5678, off=None,
                                  points=[[u32(OBJ + 0x0F), 4, 0x8000]])))
    cases.append(dict(id="seek_table_idx_wrap_mem", stage="seek", idx=0x10000000, obj=OBJ,
                      ptrs=ptrs_all, fremode="echo",
                      mem=_table_env(rec13z, 0, f0c=0, f0f=1),
                      expect=dict(ret=None, fault="mem")))

    # ---------------- RLPKOpenByIndex ----------------
    def open_case(cid, idx, vtret=5, downret=0, vtslot=STUB_VT, expect=None):
        for name, value in (("vtret", vtret), ("downret", downret)):
            if isinstance(value, str):
                if value != "throw":
                    raise ValueError("unsupported %s sentinel: %r" % (name, value))
            elif isinstance(value, bool) or not isinstance(value, int):
                raise TypeError("unsupported %s value: %r" % (name, value))
        return dict(id=cid, stage="open", idx=idx, obj=OBJ, ptrs=ptrs_all,
                    alloc=ALLOC_CB, slots=OUT_SLOTS, pcb=PROGRESS_CB, pctx=PROGRESS_CTX,
                    vtslot=vtslot, vtret=vtret, downret=downret,
                    mem=_open_env(vtslot), expect=expect or dict(ret=0, fault="none"))

    cases.append(open_case("open_ok", 4, 5, 0, expect=dict(ret=0, fault="none")))
    cases.append(open_case("open_index_equal_count", 5, 5, 0, expect=dict(ret=3, fault="none")))
    cases.append(open_case("open_index_max", 0xFFFFFFFF, 5, 0, expect=dict(ret=3, fault="none")))
    cases.append(open_case("open_count_zero", 0, 0, 0, expect=dict(ret=3, fault="none")))
    cases.append(open_case("open_count_all_ones", 0, 0xFFFFFFFF, 0, expect=dict(ret=0, fault="none")))
    cases.append(open_case("open_callee_fail", 1, 5, 12, expect=dict(ret=12, fault="none")))
    cases.append(open_case("open_callee_throw", 1, 5, "throw", expect=dict(ret=None, fault="callee")))
    cases.append(open_case("open_count_throw", 1, "throw", 0, expect=dict(ret=None, fault="callee")))
    return cases


# ------------------------------------------------------------- TJS 前言生成

def tjs_literal(value):
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        if value < 0:
            raise ValueError("negative literal: %r" % (value,))
        return str(value)
    if value is None:
        return "void"
    if isinstance(value, str):
        if value == "HANDLE":
            return str(HANDLE_TOKEN)
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(tjs_literal(v) for v in value) + "]"
    if isinstance(value, dict):
        return "%[ " + ", ".join(k + ": " + tjs_literal(v) for k, v in value.items()) + " ]"
    raise TypeError("cannot emit TJS literal for %r" % (value,))


def emit_prologue_io(nonce, cases):
    lines = ['global.C0Mode = "io";',
             'global.C0Nonce = ' + tjs_literal(nonce) + ';',
             'global.C0Iat = ' + str(STUB_SEEK) + ';',
             'global.C0Cases = [']
    lines.append("    " + ",\n    ".join(tjs_literal(case) for case in cases))
    lines.append("];")
    return "\n".join(lines) + "\n"


def emit_prologue_bulk(nonce, chunk, records, handle_token):
    def arr(name, values):
        return 'global.%s = [%s];' % (name, ", ".join(str(u32(v)) for v in values))
    lines = ['global.C0Mode = "bulk";',
             'global.C0Nonce = ' + tjs_literal(nonce) + ';',
             'global.C0Chunk = ' + str(chunk) + ';',
             'global.C0Count = ' + str(len(records)) + ';',
             'global.C0Handle = ' + str(u32(handle_token)) + ';',
             'global.C0Iat = ' + str(STUB_SEEK) + ';',
             arr("C0Idx", [r[0] for r in records]),
             arr("C0Flag", [r[1] for r in records]),
             arr("C0Stored", [r[2] for r in records]),
             arr("C0Size", [r[3] for r in records]),
             arr("C0Off", [r[4] for r in records])]
    return "\n".join(lines) + "\n"


def build_startup(module_src, fixture_src, prologue):
    return prologue + "\n" + module_src + "\n" + fixture_src + "\n"


# ------------------------------------------------------------------- Unicorn

class GuestHost(object):
    """原 CPU 侧：Unicorn 镜像 + 只读句柄桥 + 有序事件记录。"""

    def __init__(self, exe_path):
        from unicorn import (UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE,
                             UC_MEM_READ, UC_MEM_WRITE)
        from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_ECX,
                                       UC_X86_REG_ESP)
        self.pe_min = load_module(REVERSE_DIR / "pe_min.py", "pe_min")
        self.vm_micro = load_module(TOOLS_DIR / "lucifen_vm_micro.py", "vm_micro")
        self.thiscall = load_module(TOOLS_DIR / "lucifen_thiscall_probe.py", "thiscall")
        self.io_guest = load_module(TOOLS_DIR / "lucifen_readonly_io_guest.py", "io_guest")
        self.io_bridge = load_module(TOOLS_DIR / "lucifen_readonly_io_bridge.py", "io_bridge")

        self.UC_X86_REG_EAX = UC_X86_REG_EAX
        self.UC_X86_REG_ECX = UC_X86_REG_ECX
        self.UC_X86_REG_ESP = UC_X86_REG_ESP
        self.UC_MEM_READ = UC_MEM_READ
        self.UC_MEM_WRITE = UC_MEM_WRITE

        self.exe_path = Path(exe_path)
        self.pe = self.pe_min.PE(str(self.exe_path))
        self.uc = self.vm_micro.map_pe(self.pe)
        self.uc.mem_map(EXTRA_STACK_LO, EXTRA_STACK_HI - EXTRA_STACK_LO, 7)  # UC_PROT_ALL

        self.files = self.io_bridge.ReadOnlyFiles([str(self.exe_path)])
        token, err = self.files.open(str(self.exe_path))
        if err != 0 or token == self.io_bridge.OPEN_FAILED_TOKEN:
            raise RuntimeError("ReadOnlyFiles.open failed: err=%d" % err)
        self.token = token
        self.seek_log = []
        self.proxy = _RecordingFiles(self.files, self.seek_log)

        self.events = []
        self.host_errors = []
        self.uc.hook_add(UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, self._on_mem)
        self.uc.hook_add(UC_HOOK_CODE, self._on_code)

        self.uc.mem_write(STUB_SEEK, b"\xC2\x10\x00")          # ret 0x10（stdcall 4 参数）
        self.uc.mem_write(IAT_ADDR, struct.pack("<I", STUB_SEEK))

    # ---- 基础读写
    def r32(self, addr):
        return struct.unpack("<I", bytes(self.uc.mem_read(addr, 4)))[0]

    def w32(self, addr, value):
        self.uc.mem_write(u32(addr), struct.pack("<I", u32(value)))

    def w8(self, addr, value):
        self.uc.mem_write(u32(addr), bytes((value & 0xFF,)))

    def read_mem(self, addr, size):
        return bytes(self.uc.mem_read(u32(addr), size))

    # ---- 事件钩子
    def _on_mem(self, uc, access, address, size, value, user):
        if not (W_LO <= address < W_HI or address == IAT_ADDR):
            return
        if access == self.UC_MEM_READ:
            raw = bytes(uc.mem_read(address, size))
            self.events.append("R %d %d %d" % (size, address, int.from_bytes(raw, "little")))
        elif access == self.UC_MEM_WRITE:
            self.events.append("W %d %d %d" % (size, address, value & ((1 << (8 * size)) - 1)))

    def _on_code(self, uc, address, size, user):
        if address == STUB_SEEK:
            self._handle_seek()
        elif address == STUB_VT:
            self.events.append("I %d %d 0" % (STUB_VT, uc.reg_read(self.UC_X86_REG_ECX)))
        elif address == READ_FN:
            esp = uc.reg_read(self.UC_X86_REG_ESP)
            obj = uc.reg_read(self.UC_X86_REG_ECX)
            args = [self.r32(esp + 4 + 4 * i) for i in range(5)]
            self.events.append("I %d %d 5 %s" % (READ_FN, obj, " ".join(str(a) for a in args)))

    def _handle_seek(self):
        uc = self.uc
        esp = uc.reg_read(self.UC_X86_REG_ESP)
        handle = self.r32(esp + 4)
        low = self.r32(esp + 8)
        high = self.r32(esp + 12)
        method = self.r32(esp + 16)
        target = self.r32(IAT_ADDR)
        self.events.append("F %d 4 %d %d %d %d" % (target, handle, low, high, method))
        try:
            new_low, err = self.io_guest.bridge_SetFilePointer(
                self.proxy, uc.mem_read, uc.mem_write, handle, low, high, method)
        except ValueError as exc:
            self.host_errors.append(str(exc))
            new_low = 0xFFFFFFFF
        uc.reg_write(self.UC_X86_REG_EAX, u32(new_low))

    # ---- 客体装载
    def reset_window(self):
        self.uc.mem_write(W_LO, b"\x00" * (W_HI - W_LO))
        self.uc.mem_write(STUB_SEEK, b"\xC2\x10\x00")
        self.uc.mem_write(IAT_ADDR, struct.pack("<I", STUB_SEEK))

    def apply_mem(self, entries):
        for entry in entries:
            addr = entry[0]
            if isinstance(addr, str):
                continue
            width = entry[1]
            value = entry[2]
            count = entry[3]
            if value == "HANDLE":
                value = self.token
            if width == 0:
                self.uc.mem_write(u32(addr), bytes((value & 0xFF,)) * count)
            elif width == 1:
                self.w8(addr, value)
            else:
                self.w32(addr, value)

    def patch_cells(self, entries=None):
        for cell, size in CELLS:
            self.uc.mem_write(cell - 4, b"\xA5" * (size + 8))

    # ---- 执行
    def _run(self, address, args, obj):
        self.events = []
        self.host_errors = []
        try:
            ret = self.thiscall.invoke_thiscall_args(
                self.uc, address, obj, list(args), count=2000000, timeout=0,
                esp0=STACK_ESP0, sentinel=SENTINEL)
            return dict(fault="none", ret=u32(ret))
        except Exception as exc:               # UcError 等
            message = str(exc)
            if "INSN_INVALID" in message or "INVALID_INSN" in message:
                return dict(fault="callee", ret=None, error=message)
            if "UNMAPPED" in message or "Invalid memory" in message:
                return dict(fault="mem", ret=None, error=message)
            return dict(fault="other", ret=None, error=message)

    def run_seek(self, idx, ptrs, obj=OBJ):
        result = self._run(SEEK_FN, [u32(idx), ptrs[0], ptrs[1], ptrs[2], ptrs[3]], obj)
        result["events"] = list(self.events)
        result["host_errors"] = list(self.host_errors)
        return result

    def run_open(self, case):
        vtret = case["vtret"]
        downret = case["downret"]
        if case.get("vtthrow") or vtret == "throw":
            self.uc.mem_write(STUB_VT, b"\x0F\x0B")
        else:
            self.uc.mem_write(STUB_VT, b"\xB8" + struct.pack("<I", u32(vtret)) + b"\xC3")
        if case.get("downthrow") or downret == "throw":
            self.uc.mem_write(READ_FN, b"\x0F\x0B")
        else:
            self.uc.mem_write(READ_FN, b"\xB8" + struct.pack("<I", u32(downret))
                              + b"\xC2\x14\x00")
        self.uc.ctl_remove_cache(STUB_VT, STUB_VT + 8)
        self.uc.ctl_remove_cache(READ_FN, READ_FN + 8)
        result = self._run(OPEN_FN, [u32(case["idx"]), ALLOC_CB, OUT_SLOTS,
                                     PROGRESS_CB, PROGRESS_CTX], OBJ)
        result["events"] = list(self.events)
        result["host_errors"] = list(self.host_errors)
        return result

    # ---- 终态读取
    def cell4(self, addr):
        return int.from_bytes(self.read_mem(addr, 4), "little")

    def cells(self):
        return {name: self.cell4(addr) for name, addr in
                (("flag", OUT_FLAG), ("stored", OUT_STORED),
                 ("size", OUT_SIZE), ("off", OUT_OFF))}

    def guards_ok(self):
        for cell, size in CELLS:
            head = self.read_mem(cell - 4, 4)
            tail = self.read_mem(cell + size, 4)
            if head != bytes((GUARD,)) * 4 or tail != bytes((GUARD,)) * 4:
                return 0
        return 1

    def close(self):
        try:
            self.files.close_all()
        except Exception:
            pass


class _RecordingFiles(object):
    """ReadOnlyFiles 的有序事件代理：记录每次 SetFilePointer 调用。"""

    def __init__(self, inner, log):
        self.inner = inner
        self.log = log

    def open(self, path):
        return self.inner.open(path)

    def read(self, token, count):
        return self.inner.read(token, count)

    def seek(self, token, low_signed, method):
        result = self.inner.seek(token, low_signed, method)
        self.log.append(dict(token=token, low_signed=low_signed, method=method,
                             new_low=result[0], error=result[1]))
        return result

    def close(self, token):
        return self.inner.close(token)

    def close_all(self):
        return self.inner.close_all()


# ------------------------------------------------------------------ 引擎跑夹具

def find_console_text(evidence_dir, candidates, nonce):
    """在 console log / stdout / stderr 中找出含本次 nonce 的唯一来源。"""
    sources = []
    for item in candidates:
        if item.is_file():
            sources.append(item)
    for extra in ("stdout.bin", "stderr.bin"):
        p = evidence_dir / extra
        if p.is_file():
            sources.append(p)
    searched = []
    for path in sources:
        raw = path.read_bytes()
        decoded = []
        if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
            decoded.append(("utf-16", raw.decode("utf-16", errors="replace")))
        else:
            decoded.append(("utf-16-le", raw.decode("utf-16-le", errors="replace")))
            decoded.append(("utf-8", raw.decode("utf-8", errors="replace")))
            decoded.append(("latin-1", raw.decode("latin-1", errors="replace")))
        for enc, text in decoded:
            searched.append(dict(path=str(path), encoding=enc,
                                 has_nonce=("C0_BEGIN " + nonce) in text))
            if ("C0_BEGIN " + nonce) in text:
                lines = []
                for line in text.splitlines(True):
                    body = line.rstrip("\r\n")
                    if (len(body) >= 10 and body[2] == ":" and body[5] == ":" and body[8] == " " and
                            body[0:2].isdigit() and body[3:5].isdigit() and body[6:8].isdigit() and
                            body[9:].startswith("C0_")):
                        line = body[9:] + line[len(body):]
                    lines.append(line)
                return path, "".join(lines), searched, raw
    return None, "", searched, b""


def run_fixture(engine, job_dir, startup_src, nonce, performance_runtime):
    runtime = job_dir / "runtime"
    game = runtime / "game"
    savedata = runtime / "savedata"
    evidence = job_dir / "engine-evidence"
    for directory in (game, savedata, evidence):
        directory.mkdir(parents=True, exist_ok=True)
    (game / "startup.tjs").write_bytes(startup_src.encode("utf-8"))

    command = [str(engine), str(game), "-datapath=" + str(savedata) + os.sep,
               "-readencoding=UTF-8", "-startup=startup.tjs", "-userconf=no"]
    started = time.time_ns()
    process = performance_runtime.execute(command, runtime, ENGINE_TIMEOUT, evidence)

    candidates = []
    for base in (savedata, game, runtime):
        if base.is_dir():
            candidates.extend(sorted(base.glob("*.log")))
            candidates.extend(sorted(base.glob("*.txt")))
    ordered = [p for p in candidates if p.name == "krkr.console.log"]
    ordered += [p for p in candidates if p.name != "krkr.console.log"]
    path, text, searched, raw = find_console_text(evidence, ordered, nonce)
    fresh = bool(path) and path.stat().st_mtime_ns >= started
    return dict(process=process, path=None if path is None else str(path), text=text,
                searched=searched, fresh=fresh, argv=command,
                raw_sha256=hashlib.sha256(raw).hexdigest(), started_ns=started)


def parse_verdict_line(text, nonce):
    prefix = "C0_VERDICT " + nonce + " "
    hits = [line for line in text.splitlines() if line.startswith(prefix)]
    if len(hits) != 1:
        return None
    parts = hits[0][len(prefix):].split()
    if len(parts) != 2:
        return None
    state, counter = parts
    if "/" not in counter:
        return None
    passed, total = counter.split("/", 1)
    if not passed.isdigit() or not total.isdigit():
        return None
    return dict(state=state, passed=int(passed), total=int(total))


def parse_case_block(text, case_id):
    head = "C0_CASE " + case_id + " "
    out = dict(ret=None, fault=None, cell=None, guards=None, events=[], points=[], check=None)
    for line in text.splitlines():
        if not line.startswith(head):
            continue
        body = line[len(head):]
        if body.startswith("RET "):
            out["ret"] = int(body[4:])
        elif body.startswith("FAULT "):
            out["fault"] = body[6:]
        elif body.startswith("CELL "):
            parts = [int(x) for x in body[5:].split()]
            out["cell"] = parts[:4]
            out["guards"] = parts[4]
        elif body.startswith("EV "):
            out["ev_count"] = int(body[3:])
        elif body.startswith("E "):
            rest = body[2:]
            idx, _, text_part = rest.partition(" ")
            out["events"].append((int(idx), text_part))
        elif body.startswith("PT "):
            parts = body[3:].split()
            out["points"].append((int(parts[1]), int(parts[2]), int(parts[3])))
        elif body.startswith("CHK "):
            parts = body[4:].split(None, 1)
            out["check"] = parts[0]
            out["check_reason"] = parts[1] if len(parts) > 1 else ""
    out["events"] = [text for _, text in sorted(out["events"])]
    return out


def parse_bulk_records(text, chunk):
    prefix = "C0_RB %d " % chunk
    records = []
    for line in text.splitlines():
        if not line.startswith(prefix):
            continue
        parts = line.split()
        if len(parts) != 10:
            raise ValueError("malformed C0_RB line: " + line)
        records.append(dict(index=int(parts[2]), ret=int(parts[3]),
                            cells=[int(parts[4]), int(parts[5]), int(parts[6]), int(parts[7])],
                            guards=int(parts[8]), evcount=int(parts[9])))
    return records


def expected_cell(value, size):
    if value is None:
        return 0xA5A5A5A5
    if size == 1:
        return u32(0xA5A5A500 + (value & 0xFF))
    return u32(value)


# ------------------------------------------------------------------- 参考计算

def reference_io(host, cases):
    refs = {}
    ptrs_map = {}
    for case in cases:
        host.reset_window()
        host.apply_mem(case["mem"])
        if case["stage"] == "seek":
            result = host.run_seek(case["idx"], case["ptrs"], case["obj"])
        else:
            result = host.run_open(case)
        result["cells"] = host.cells()
        result["guards"] = host.guards_ok()
        result["seeks"] = list(host.seek_log)
        refs[case["id"]] = result
        ptrs_map[case["id"]] = list(case["ptrs"])
    return refs


def reference_bulk(host, records):
    host.reset_window()
    host.apply_mem([_d(OBJ + 0x38, CACHE), _d(OBJ + 8, host.token),
                    _b(OBJ + 0xc, 0), _b(OBJ + 0xf, 0), _d(OBJ + 0x2c, 0)])
    setup = []
    for i, rec in enumerate(records):
        ent = u32(ENT + i * ENT_STRIDE)
        setup.append(_d(CACHE + i * 8, 0))
        setup.append(_d(CACHE + i * 8 + 4, ent))
        setup.append(_b(ent + 0x1D, rec[1]))
        setup.append(_d(ent + 4, rec[2]))
        setup.append(_d(ent + 8, rec[3]))
        setup.append(_d(ent + 0x14, rec[4]))
    host.apply_mem(setup)

    out = []
    for i, rec in enumerate(records):
        host.patch_cells()
        result = host.run_seek(rec[0], [OUT_FLAG, OUT_STORED, OUT_SIZE, OUT_OFF])
        cells = host.cells()
        out.append(dict(index=rec[0], source_index=rec[5] if len(rec) > 5 else i,
                        ret=result["ret"], fault=result["fault"],
                        cells=[cells["flag"], cells["stored"], cells["size"], cells["off"]],
                        guards=host.guards_ok(), evcount=len(result["events"]),
                        seeks=len(host.seek_log)))
    return out


# --------------------------------------------------------------------- bulk 源

def _safe_close(obj):
    close = getattr(obj, "close", None)
    if callable(close):
        try:
            close()
        except Exception:
            pass


def load_lpk_media(explicit):
    if explicit:
        return load_module(explicit, "lpk_media")
    candidates = [REVERSE_DIR / "lpk_media.py", TOOLS_DIR / "lpk_media.py",
                  PROG_ROOT / "逆向引擎" / "lpk_media.py",
                  WORKSPACE_DEFAULT / "工程" / "我们没有翅膀R" / "工具" / "lpk_media.py"]
    for path in candidates:
        if path.is_file():
            return load_module(path, "lpk_media")
    raise RuntimeError("lpk_media not found; pass --lpk-media. searched: "
                       + ", ".join(str(p) for p in candidates))


def _entry_value(entry, field, aliases, tuple_map, explicit_map):
    key = explicit_map.get(field)
    if isinstance(entry, dict):
        if key is not None:
            if key not in entry:
                raise ValueError("entry has no key %r (keys=%r)" % (key, sorted(entry)))
            return entry[key]
        hits = [name for name in aliases if name in entry]
        if len(hits) == 1:
            return entry[hits[0]]
        if not hits:
            raise ValueError("entry field %r not found (aliases=%r, keys=%r)"
                             % (field, aliases, sorted(entry)))
        raise ValueError("ambiguous entry field %r: %r" % (field, hits))
    if isinstance(entry, (list, tuple)):
        position = explicit_map.get(field)
        if position is None:
            position = tuple_map.get(field)
        if position is None:
            raise ValueError("tuple entries need --ent-tuple-map for field %r (len=%d)"
                             % (field, len(entry)))
        if not isinstance(position, int) or not 0 <= position < len(entry):
            raise ValueError("tuple index out of range for %r: %r" % (field, position))
        return entry[position]
    for name in aliases:
        if hasattr(entry, name):
            return getattr(entry, name)
    if hasattr(entry, "__dict__"):
        return _entry_value(entry.__dict__, field, aliases, tuple_map, explicit_map)
    raise ValueError("unsupported entry type: %r" % (type(entry),))


ENTRY_ALIASES = {
    "flag": ("flag", "eflags", "entry_flag", "type", "kind", "compress", "f"),
    "stored": ("stored", "sc", "storedlen", "stored_len", "size_stored", "packed", "compress_len"),
    "size": ("size", "so", "decodedlen", "decoded_len", "outlen", "size_decoded", "raw_len"),
    "offset": ("offset", "off", "fileoff", "file_offset", "dataoffset", "data_offset", "pos"),
    "sourceindex": ("sourceindex", "source_index", "srcindex", "srci", "index", "name"),
}


def _index_metadata(path, mm, f, flags, records, source_index):
    try:
        header = bytes(mm[:8])
    except Exception:
        try:
            pos = f.tell()
            f.seek(0)
            header = f.read(8)
            f.seek(pos)
        except Exception:
            header = b''
    header_sha256 = hashlib.sha256(header).hexdigest()
    canonical = '\n'.join(
        '%d %d %d %d %d' % (i, rec[1], rec[2], rec[3], rec[4])
        for i, rec in enumerate(records))
    index_dec_sha256 = sha256_text(canonical)
    sourceindex_sha256 = sha256_text('\n'.join(str(i) for i in source_index))
    source_size = Path(path).stat().st_size
    source_sha256 = sha256_text(json.dumps(dict(
        header_sha256=header_sha256,
        index_dec_sha256=index_dec_sha256,
        sourceindex_sha256=sourceindex_sha256,
        source_size=source_size,
        record_count=len(records),
        flags=(int(flags) & 0xFFFFFFFF) if isinstance(flags, int) else str(flags),
    ), sort_keys=True, separators=(',', ':')))
    return dict(source_sha256=source_sha256,
                source_sha256_range='8B LPK header + normalized decrypted index records [local_i, eflags, sc, effective_so, off] (archive body excluded)',
                source_size=source_size,
                header_sha256=header_sha256,
                index_dec_sha256=index_dec_sha256,
                sourceindex_sha256=sourceindex_sha256)


def read_tier(module, path, tuple_map, explicit_map):
    path = Path(path)
    loaded = module.load(str(path))
    if isinstance(loaded, dict):
        f = loaded.get("f")
        mm = loaded.get("mm")
        flags = loaded.get("flags")
        ents = loaded.get("ents")
        if ents is None or not hasattr(ents, "items"):
            _safe_close(mm)
            _safe_close(f)
            raise ValueError("lpk_media dict entries must be a name->entry mapping")
        records = []
        source_index = []
        try:
            for i, (name, entry) in enumerate(sorted(ents.items(), key=lambda item: str(item[0]))):
                if not isinstance(entry, dict):
                    raise ValueError("lpk_media dict entries must map names to dicts; got %r for %r"
                                     % (type(entry), name))
                eflags = int(_entry_value(entry, "flag", ENTRY_ALIASES["flag"], tuple_map, explicit_map)) & 0xFF
                sc = int(_entry_value(entry, "stored", ENTRY_ALIASES["stored"], tuple_map, explicit_map)) & 0xFFFFFFFF
                so = int(_entry_value(entry, "size", ENTRY_ALIASES["size"], tuple_map, explicit_map)) & 0xFFFFFFFF
                off = int(_entry_value(entry, "offset", ENTRY_ALIASES["offset"], tuple_map, explicit_map)) & 0xFFFFFFFF
                records.append([i, eflags, sc, so if so else sc, off])
                source_index.append(str(name))
            index_meta = _index_metadata(path, mm, f, flags, records, source_index)
        finally:
            _safe_close(mm)
            _safe_close(f)
        return records, source_index, index_meta
    if not isinstance(loaded, tuple) or len(loaded) != 6:
        raise ValueError("lpk_media.load must return (f, mm, k1, k2, flags, ents); got %r"
                         % (type(loaded),))
    f, mm, _k1, _k2, _flags, ents = loaded
    if ents is None or not hasattr(ents, "__len__"):
        _safe_close(mm)
        _safe_close(f)
        raise ValueError("lpk_media entries not indexable")
    records = []
    source_index = []
    try:
        for i, entry in enumerate(ents):
            records.append([i,
                            int(_entry_value(entry, "flag", ENTRY_ALIASES["flag"], tuple_map, explicit_map)) & 0xFF,
                            int(_entry_value(entry, "stored", ENTRY_ALIASES["stored"], tuple_map, explicit_map)) & 0xFFFFFFFF,
                            int(_entry_value(entry, "size", ENTRY_ALIASES["size"], tuple_map, explicit_map)) & 0xFFFFFFFF,
                            int(_entry_value(entry, "offset", ENTRY_ALIASES["offset"], tuple_map, explicit_map)) & 0xFFFFFFFF])
            try:
                si = _entry_value(entry, "sourceindex", ENTRY_ALIASES["sourceindex"], tuple_map, explicit_map)
            except ValueError:
                si = i
            source_index.append(si if isinstance(si, str) else int(si))
        index_meta = _index_metadata(path, mm, f, _flags, records, source_index)
    finally:
        _safe_close(mm)
        _safe_close(f)
    return records, source_index, index_meta


# ------------------------------------------------------------------- 子任务

def run_engine_job(job_dir, engine, startup_src, nonce, performance_runtime):
    return run_fixture(engine, job_dir, startup_src, nonce, performance_runtime)


def validate_child_job(ws, task_path, task) -> Path:
    guard = load_workspace_guard(ws)
    raw_task_path = Path(task_path)
    raw_job_dir = Path(task["job_dir"])

    guard(str(raw_task_path), file=True)
    guard(str(raw_job_dir), file=False)

    task_path_resolved = no_reparse(raw_task_path)
    job_dir_resolved = no_reparse(raw_job_dir)

    if not task_path_resolved.is_file():
        raise ValueError("child task path must be an existing file: " + str(task_path_resolved))
    if not job_dir_resolved.is_dir():
        raise ValueError("child job_dir must be an existing directory: " + str(job_dir_resolved))

    for target, label in ((task_path_resolved, "task"), (job_dir_resolved, "job_dir")):
        if not (target == ws or ws in target.parents):
            raise ValueError(label + " must live inside the workspace: " + str(target))
        rel = target.relative_to(ws)
        if not rel.parts or rel.parts[0] not in ("子代理工作区", "临时"):
            raise ValueError(label + " must be under 临时/ or 子代理工作区/")
        for part in rel.parts:
            if part.casefold() in ("原版", "备份", "成品", ".git"):
                raise ValueError("protected " + label + " path: " + str(rel))

    if task_path_resolved.name != "task.json":
        raise ValueError("child task file must be named task.json: " + str(task_path_resolved))
    if task_path_resolved.parent != job_dir_resolved:
        raise ValueError("child task.json must live directly inside job_dir: " + str(task_path_resolved))
    return job_dir_resolved


def run_child_job(task_path):
    task_path = Path(task_path)
    ws = find_workspace()
    guard = load_workspace_guard(ws)
    guard(str(task_path), file=True)
    task = json.loads(task_path.read_text(encoding="utf-8"))
    job_dir = validate_child_job(ws, task_path, task)
    verdict = dict(stage=task['stage'], arch=task['arch'], tier=task.get('tier'),
                   chunk=task.get('chunk'), status='FAIL', reasons=[],
                   nonce=task['nonce'], source_sha256=task.get('source_sha256'),
                   source_sha256_range=task.get('source_sha256_range'),
                   source_size=task.get('source_size'),
                   header_sha256=task.get('header_sha256'),
                   index_dec_sha256=task.get('index_dec_sha256'),
                   sourceindex_sha256=task.get('sourceindex_sha256'))
    performance_runtime = load_module(TOOLS_DIR / "performance_runtime.py", "perf")
    module_src = Path(task["module"]).read_text(encoding="utf-8")
    fixture_src = Path(task["fixture"]).read_text(encoding="utf-8")
    engine = Path(task["engine"])
    if not engine.is_file():
        verdict["reasons"].append("engine-missing: " + str(engine))
        write_json(job_dir / "verdict.json", verdict)
        print(json.dumps(verdict, ensure_ascii=False))
        return 1

    host = None
    try:
        host = GuestHost(Path(task["exe"]))
        verdict["handle_token"] = host.token
        if task["stage"] == "io":
            cases = build_io_cases()
            for case in cases:
                for entry in case["mem"]:
                    if entry[2] == "HANDLE":
                        entry[2] = host.token
            refs = reference_io(host, cases)
            prologue = emit_prologue_io(task["nonce"], cases)
            engine_result = run_engine_job(job_dir, engine,
                                           build_startup(module_src, fixture_src, prologue),
                                           task["nonce"], performance_runtime)
            verdict.update(engine=dict(returncode=engine_result["process"]["returncode"],
                                       timed_out=engine_result["process"]["timed_out"],
                                       cleanup_ok=engine_result["process"]["cleanup_ok"],
                                       fresh_log=engine_result["fresh"],
                                       console=engine_result["path"],
                                       raw_sha256=engine_result["raw_sha256"]))
            if not engine_result["text"]:
                verdict["reasons"].append("console-not-found")
                verdict["searched"] = engine_result["searched"]
                write_json(job_dir / "verdict.json", verdict)
                print(json.dumps(verdict, ensure_ascii=False))
                return 1
            check_io(verdict, cases, refs, engine_result)
        else:
            records = [tuple(r) for r in task["records"]]
            refs = reference_bulk(host, records)
            prologue = emit_prologue_bulk(task["nonce"], task["chunk"], records, host.token)
            engine_result = run_engine_job(job_dir, engine,
                                           build_startup(module_src, fixture_src, prologue),
                                           task["nonce"], performance_runtime)
            verdict.update(engine=dict(returncode=engine_result["process"]["returncode"],
                                       timed_out=engine_result["process"]["timed_out"],
                                       cleanup_ok=engine_result["process"]["cleanup_ok"],
                                       fresh_log=engine_result["fresh"],
                                       console=engine_result["path"],
                                       raw_sha256=engine_result["raw_sha256"]))
            if not engine_result["text"]:
                verdict["reasons"].append("console-not-found")
                verdict["searched"] = engine_result["searched"]
                write_json(job_dir / "verdict.json", verdict)
                print(json.dumps(verdict, ensure_ascii=False))
                return 1
            check_bulk(verdict, task, records, refs, engine_result)
    except Exception as exc:
        verdict["reasons"].append("child-exception: %s: %s" % (type(exc).__name__, exc))
    finally:
        if host is not None:
            host.close()

    verdict["status"] = "PASS" if not verdict["reasons"] else "FAIL"
    write_json(job_dir / "verdict.json", verdict)
    print(json.dumps({k: verdict[k] for k in ("stage", "arch", "tier", "chunk", "status")}
                     | {"reasons": verdict["reasons"]}, ensure_ascii=False))
    return 0 if verdict["status"] == "PASS" else 1


def check_io(verdict, cases, refs, engine_result):
    """原 CPU（Unicorn）参考 vs 目标 TJS：逐事件、终态四槽、守卫与自检。"""
    text = engine_result["text"]
    reasons = verdict["reasons"]
    nonce = verdict.get("nonce") or ""
    verdict["cases"] = len(cases)
    verdict["case_failures"] = []
    verdict["event_mismatch"] = 0
    verdict["events_compared"] = 0
    verdict["points_compared"] = 0
    line = parse_verdict_line(text, nonce)
    if line is None:
        reasons.append("io-verdict-line missing/duplicated (nonce=%s)" % nonce)
    elif line["state"] != "PASS" or line["passed"] != len(cases) \
            or line["total"] != len(cases):
        reasons.append("io-verdict %s %d/%d" % (line["state"], line["passed"], line["total"]))
    failed = 0
    for case in cases:
        cid = case["id"]
        ref = refs[cid]
        got = parse_case_block(text, cid)
        why = []
        if got["fault"] is None:
            why.append("missing-block")
        else:
            if got["fault"] != ref["fault"]:
                why.append("fault ref=%s target=%s" % (ref["fault"], got["fault"]))
            if ref["fault"] == "none" and got["ret"] is not None:
                if u32(got["ret"]) != u32(ref["ret"]):
                    why.append("ret ref=%s target=%s" % (u32(ref["ret"]), u32(got["ret"])))
            want = [u32(ref["cells"]["flag"]), u32(ref["cells"]["stored"]),
                    u32(ref["cells"]["size"]), u32(ref["cells"]["off"])]
            if got["cell"] != want:
                why.append("cells ref=%r target=%r" % (want, got["cell"]))
            if got["guards"] != (1 if ref["guards"] else 0):
                why.append("guards ref=%s target=%s" % (ref["guards"], got["guards"]))
            if got["events"] != ref["events"]:
                verdict["event_mismatch"] += 1
                first = 0
                span = min(len(got["events"]), len(ref["events"]))
                while first < span and got["events"][first] == ref["events"][first]:
                    first += 1
                why.append("events differ at %d (ref=%r target=%r)"
                           % (first,
                              ref["events"][first] if first < len(ref["events"]) else None,
                              got["events"][first] if first < len(got["events"]) else None))
            else:
                verdict["events_compared"] += len(ref["events"])
            if got["points"]:
                verdict["points_compared"] += len(got["points"])
            if got["check"] != "PASS":
                why.append("fixture-selfcheck %s %s" % (got["check"], got.get("check_reason", "")))
        if why:
            failed += 1
            if len(verdict["case_failures"]) < 8:
                verdict["case_failures"].append(dict(id=cid, why=why))
    if failed:
        reasons.append("io-target-vs-cpu %d/%d case(s) differ" % (failed, len(cases)))
    if verdict["event_mismatch"]:
        reasons.append("io-event-mismatch %d case(s)" % verdict["event_mismatch"])
    if verdict["engine"]["timed_out"]:
        reasons.append("engine-timeout")
    if not verdict["engine"]["cleanup_ok"]:
        reasons.append("engine-cleanup")
    if verdict["engine"]["returncode"] != 0:
        reasons.append("engine-exit %r" % (verdict["engine"]["returncode"],))
    if not verdict["engine"]["fresh_log"]:
        reasons.append("stale-console")


def check_bulk(verdict, task, records, refs, engine_result):
    text = engine_result["text"]
    reasons = verdict["reasons"]
    matched = 0
    mismatch = []
    ref_meta_mismatch = 0
    evcount_mismatch = 0
    guard_fail = 0
    emitted = parse_bulk_records(text, task["chunk"])
    if len(emitted) != len(records):
        reasons.append("record-count engine=%d expected=%d" % (len(emitted), len(records)))
    for i, rec in enumerate(records):
        ref = refs[i]
        expected_ret = 6 if (rec[4] & 0xFFFFFFFF) >= 0x80000000 else 0
        if ref["fault"] != "none" or ref["ret"] != expected_ret \
                or ref["cells"] != [expected_cell(rec[1], 1), rec[2], rec[3], rec[4]] \
                or ref["guards"] != 1:
            ref_meta_mismatch += 1
        if not ref["guards"]:
            guard_fail += 1
        if i >= len(emitted):
            continue
        got = emitted[i]
        ok = (got["ret"] == ref["ret"] and got["cells"] == ref["cells"]
              and got["guards"] == ref["guards"] and got["index"] == rec[0])
        if ok:
            matched += 1
        elif len(mismatch) < 5:
            mismatch.append(dict(i=i, sourceindex=rec[0], ref=dict(ret=ref["ret"], cells=ref["cells"],
                                                                   guards=ref["guards"]),
                                 target=dict(ret=got["ret"], cells=got["cells"], guards=got["guards"])))
        if got["evcount"] != ref["evcount"]:
            evcount_mismatch += 1
    verdict["records"] = len(records)
    verdict["matched"] = matched
    verdict["mismatch"] = mismatch
    verdict["reference_metadata_mismatch"] = ref_meta_mismatch
    verdict["evcount_mismatch"] = evcount_mismatch
    verdict["guard_fail"] = guard_fail
    if matched != len(records):
        reasons.append("target-mismatch %d/%d" % (matched, len(records)))
    if ref_meta_mismatch:
        reasons.append("reference-vs-metadata %d record(s)" % ref_meta_mismatch)
    if guard_fail:
        reasons.append("guard damaged in %d record(s)" % guard_fail)
    if evcount_mismatch:
        reasons.append("event-count mismatch %d record(s)" % evcount_mismatch)
    if verdict["engine"]["timed_out"]:
        reasons.append("engine-timeout")
    if not verdict["engine"]["cleanup_ok"]:
        reasons.append("engine-cleanup")
    if verdict["engine"]["returncode"] != 0:
        reasons.append("engine-exit %r" % (verdict["engine"]["returncode"],))
    if not verdict["engine"]["fresh_log"]:
        reasons.append("stale-console")


# ------------------------------------------------------------------- 父流程

def write_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def build_jobs(args, ws, run_dir, module_path, fixture_path, exe_path):
    jobs = []
    arches = [a for a in args.arch.split(",") if a]
    engines = {"32": args.engine32, "64": args.engine64}
    for arch in arches:
        engine = engines.get(arch)
        if not engine:
            raise ValueError("missing --engine%s for arch %s" % (arch, arch))
    if args.stage in ("io", "all"):
        for arch in arches:
            jobs.append(dict(stage="io", arch=int(arch), engine=str(engines[arch]),
                             module=str(module_path), fixture=str(fixture_path), exe=str(exe_path),
                             nonce=uuid.uuid4().hex))
    if args.stage in ("bulk", "all", "reference"):
        tiers = collect_tiers(args)
        for tier in tiers:
            chunk_count = (len(tier["records"]) + args.chunk_size - 1) // args.chunk_size
            for chunk in range(chunk_count):
                records = [list(rec) for rec in tier["records"][chunk * args.chunk_size:(chunk + 1) * args.chunk_size]]
                for i, rec in enumerate(records):
                    ordinal = rec[0]
                    rec[0] = i
                    if len(rec) > 5:
                        rec.insert(5, ordinal)
                    else:
                        rec.append(ordinal)
                for arch in arches:
                    jobs.append(dict(stage='bulk', arch=int(arch), tier=tier['name'],
                                     chunk=chunk, records=records,
                                     source_sha256=tier['source_sha256'],
                                     source_sha256_range=tier['source_sha256_range'],
                                     source_size=tier['source_size'],
                                     header_sha256=tier['header_sha256'],
                                     index_dec_sha256=tier['index_dec_sha256'],
                                     sourceindex_sha256=tier['sourceindex_sha256'],
                                     engine=str(engines[arch]), module=str(module_path),
                                     fixture=str(fixture_path), exe=str(exe_path),
                                     nonce=uuid.uuid4().hex))
    return jobs, arches


def collect_tiers(args):
    spec = []
    if args.tier_manifest:
        data = json.loads(Path(args.tier_manifest).read_text(encoding="utf-8-sig"))
        for item in data["tiers"]:
            spec.append((item.get("name") or Path(item["path"]).stem, item["path"]))
    for item in args.lpk or []:
        if "=" in item:
            name, path = item.split("=", 1)
        else:
            name, path = Path(item).stem, item
        spec.append((name, path))
    if not spec:
        raise ValueError("bulk stage requires --tier-manifest or --lpk name=path")
    module = load_lpk_media(args.lpk_media)
    tuple_map = {}
    if args.ent_tuple_map:
        for position, field in enumerate(args.ent_tuple_map.split(",")):
            tuple_map[field.strip()] = position
    explicit_map = {}
    for pair in (args.ent_map or "").split(","):
        if not pair:
            continue
        field, _, key = pair.partition("=")
        explicit_map[field.strip()] = key.strip()
    tiers = []
    for name, path in spec:
        records, source_index, index_meta = read_tier(module, path, tuple_map, explicit_map)
        tiers.append(dict(name=name, path=str(path), records=records,
                          source_sha256=index_meta['source_sha256'],
                          source_sha256_range=index_meta['source_sha256_range'],
                          source_size=index_meta['source_size'],
                          header_sha256=index_meta['header_sha256'],
                          index_dec_sha256=index_meta['index_dec_sha256'],
                          sourceindex_sha256=index_meta['sourceindex_sha256'],
                          source_index=source_index))
    return tiers


def run_parent(args, ws, run_dir):
    performance_runtime = load_module(TOOLS_DIR / "performance_runtime.py", "perf")
    module_path = Path(args.module) if args.module else MODULE_TJS_DEFAULT
    fixture_path = Path(args.fixture) if args.fixture else FIXTURE_TJS_DEFAULT
    exe_path = Path(args.exe) if args.exe else ORIGINAL_EXE_DEFAULT
    for path, label in ((module_path, "module"), (fixture_path, "fixture"), (exe_path, "exe")):
        if not Path(path).is_file():
            raise ValueError("missing %s: %s" % (label, path))
    exe_digest = sha256_file(exe_path)
    if args.exe is None and exe_digest != ORIGINAL_EXE_SHA256:
        raise ValueError("original EXE SHA mismatch: " + exe_digest)

    run_dir.mkdir(parents=True)
    evidence = run_dir / "evidence"
    evidence.mkdir()
    jobs_dir = run_dir / "jobs"
    jobs_dir.mkdir()

    summary = dict(issue="ISSUE-20261011-02", module="r_lpk_record", stage=args.stage,
                   run_dir=str(run_dir), exe_sha256=exe_digest,
                   module_sha256=sha256_file(module_path),
                   fixture_sha256=sha256_file(fixture_path),
                   chunk_size=args.chunk_size, concurrency=args.concurrency,
                   jobs=[], passed=False, stages={}, reasons=[])

    if args.stage == "reference":
        host = GuestHost(exe_path)
        try:
            cases = build_io_cases()
            for case in cases:
                for entry in case["mem"]:
                    if entry[2] == "HANDLE":
                        entry[2] = host.token
            refs = reference_io(host, cases)
        finally:
            host.close()
        out = {cid: dict(ret=r["ret"], fault=r["fault"], cells=r["cells"],
                         guards=r["guards"], events=r["events"], seeks=r["seeks"])
               for cid, r in refs.items()}
        write_json(evidence / "io-reference.json", out)
        summary["stages"]["reference"] = dict(cases=len(out))
        summary["status"] = "REFERENCE"
        write_json(evidence / "record-summary.json", summary)
        print(json.dumps(summary, ensure_ascii=False))
        return 0

    jobs, arches = build_jobs(args, ws, run_dir, module_path, fixture_path, exe_path)
    summary["arches"] = [int(a) for a in arches]
    tasks = []
    for number, job in enumerate(jobs):
        job_id = "%s-%s-%s-%03d" % (job["stage"], job["arch"], job.get("tier") or "io", number)
        job_dir = jobs_dir / job_id
        job_dir.mkdir()
        (job_dir / "evidence").mkdir()
        task = dict(job)
        task["job_dir"] = str(job_dir)
        task_path = job_dir / "task.json"
        write_json(task_path, task)
        tasks.append((job_id, job_dir, task_path))

    def launch(item):
        job_id, job_dir, task_path = item
        argv = [sys.executable, "-X", "utf8", "-B", str(FILE_PATH),
                "--child-job", str(task_path)]
        # performance_runtime.execute 不会创建证据目录：它直接以独占方式打开证据文件，
        # 父目录缺失即 launch_error。先建目录，再执行（口径与 run_fixture 的 engine-evidence 一致）。
        parent_evidence = job_dir / "parent-evidence"
        parent_evidence.mkdir(parents=True, exist_ok=True)
        launch_error = None
        try:
            result = performance_runtime.execute(argv, run_dir, ENGINE_TIMEOUT,
                                                 parent_evidence)
        except Exception as exc:              # 未启动即失败：显式记录，绝不静默
            launch_error = "%s: %s" % (type(exc).__name__, exc)
            result = dict(returncode=None, timed_out=False, cleanup_ok=False,
                          error=launch_error)
        verdict_path = job_dir / "verdict.json"
        verdict = None
        if verdict_path.is_file():
            verdict = json.loads(verdict_path.read_text(encoding="utf-8"))
        return dict(job_id=job_id, dir=str(job_dir), process=result,
                    verdict=verdict, launch_error=launch_error)

    results = []
    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
        for item in pool.map(launch, tasks):
            results.append(item)

    arch_tiers = {}
    arch_io = {}
    passed_jobs = 0
    for item in results:
        process = item['process']
        verdict = item['verdict'] or {}
        arch = verdict.get('arch')
        if arch is not None:
            arch = int(arch)
        returncode = process.get('returncode')
        timed_out = bool(process.get('timed_out'))
        cleanup_ok = bool(process.get('cleanup_ok'))
        launch_error = item.get('launch_error')
        if not launch_error:
            for key in ('error', 'launch_error', 'exception'):
                if process.get(key):
                    launch_error = '%s: %s' % (key, process[key])
                    break
        if not launch_error and returncode is None:
            launch_error = 'child process not started (returncode=None)'
        job_reasons = list(verdict.get('reasons', []))
        if launch_error:
            job_reasons.insert(0, 'launch-error: ' + str(launch_error))
        ok = (launch_error is None and returncode == 0 and not timed_out and cleanup_ok
              and verdict.get('status') == 'PASS')
        if ok:
            passed_jobs += 1
        else:
            summary['reasons'].append('%s: %s' % (item['job_id'],
                                                  '; '.join(job_reasons) or 'no verdict'))
        summary['jobs'].append(dict(id=item['job_id'], arch=arch,
                                    stage=verdict.get('stage'), tier=verdict.get('tier'),
                                    status='PASS' if ok else 'FAIL',
                                    returncode=returncode,
                                    timed_out=timed_out,
                                    cleanup_ok=cleanup_ok,
                                    launch_error=launch_error,
                                    reasons=job_reasons))
        if verdict.get('stage') == 'io':
            key = 'io-%s' % arch
            bucket = summary['stages'].setdefault('io', {})
            bucket[key] = dict(arch=arch, status=verdict.get('status'),
                               cases=verdict.get('cases'),
                               case_failures=verdict.get('case_failures', []),
                               event_mismatch=verdict.get('event_mismatch', 0))
            arch_io[arch] = bucket[key]
        if verdict.get('stage') == 'bulk':
            arch_bucket = arch_tiers.setdefault(
                arch, dict(arch=arch, tiers={}, tier_count=0, record_count=0,
                           matched=0, chunks=0, status='PASS'))
            tier_name = verdict.get('tier')
            tier = arch_bucket['tiers'].setdefault(
                tier_name, dict(name=tier_name, arch=arch, chunks=0, records=0,
                                matched=0, status='PASS'))
            tier['chunks'] += 1
            tier['records'] += int(verdict.get('records') or 0)
            tier['matched'] += int(verdict.get('matched') or 0)
            if verdict.get('status') != 'PASS':
                tier['status'] = 'FAIL'
                arch_bucket['status'] = 'FAIL'
            tier['source_sha256'] = verdict.get('source_sha256')
            tier['source_sha256_range'] = verdict.get('source_sha256_range')
            tier['source_size'] = verdict.get('source_size')
            tier['header_sha256'] = verdict.get('header_sha256')
            tier['index_dec_sha256'] = verdict.get('index_dec_sha256')
            tier['sourceindex_sha256'] = verdict.get('sourceindex_sha256')

    summary['tiers'] = []
    summary['arch_tiers'] = []
    total_records = 0
    total_tiers = 0
    requested_arches = [int(a) for a in arches]
    for arch in requested_arches:
        bucket = arch_tiers.get(arch)
        if bucket is None:
            continue
        tiers = sorted(bucket['tiers'].values(), key=lambda t: t['name'])
        bucket['tiers'] = tiers
        bucket['tier_count'] = len(tiers)
        bucket['record_count'] = sum(int(t['records']) for t in tiers)
        bucket['matched'] = sum(int(t['matched']) for t in tiers)
        bucket['chunks'] = sum(int(t['chunks']) for t in tiers)
        summary['arch_tiers'].append(bucket)
        for tier in tiers:
            summary['tiers'].append(tier)
        total_records += bucket['record_count']
        total_tiers += bucket['tier_count']
    summary['tier_count'] = total_tiers
    summary['record_count'] = total_records
    summary['jobs_passed'] = passed_jobs
    summary['jobs_total'] = len(results)

    if not results:
        summary['reasons'].append('no-jobs')
    if args.stage in ('io', 'all'):
        for arch in requested_arches:
            if arch not in arch_io:
                summary['reasons'].append('arch %d has no io result' % arch)
    if args.stage in ('bulk', 'all'):
        for arch in requested_arches:
            bucket = arch_tiers.get(arch)
            if bucket is None:
                summary['reasons'].append('arch %d has no bulk result' % arch)
                continue
            if bucket['tier_count'] != args.expect_tiers:
                summary['reasons'].append('arch %d tier-count %d != %d'
                                          % (arch, bucket['tier_count'], args.expect_tiers))
            if bucket['record_count'] != args.expect_records:
                summary['reasons'].append('arch %d record-count %d != %d'
                                          % (arch, bucket['record_count'], args.expect_records))
    if passed_jobs != len(results):
        summary['reasons'].append('jobs %d/%d' % (passed_jobs, len(results)))
    summary['passed'] = not summary['reasons']
    summary['status'] = 'PASS' if summary['passed'] else 'FAIL'
    write_json(evidence / "record-summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False))
    return 0 if summary["passed"] else 1


def task_nonce(engine_result):
    return ""


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=False, type=Path)
    parser.add_argument("--stage", choices=("io", "bulk", "all", "reference"), default="io")
    parser.add_argument("--arch", default="32")
    parser.add_argument("--engine32", type=Path, default=WORKSPACE_DEFAULT / "工具/krkrz/krkrz_20171225/tvpwin32.exe")
    parser.add_argument("--engine64", type=Path, default=WORKSPACE_DEFAULT / "工具/krkrz/krkrz_20171225/tvpwin64.exe")
    parser.add_argument("--exe", type=Path)
    parser.add_argument("--module", type=Path)
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--lpk-media", type=Path)
    parser.add_argument("--lpk", action="append")
    parser.add_argument("--tier-manifest", type=Path)
    parser.add_argument("--ent-tuple-map")
    parser.add_argument("--ent-map")
    parser.add_argument("--chunk-size", type=int, default=512)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--expect-tiers", type=int, default=EXPECT_TIERS_DEFAULT)
    parser.add_argument("--expect-records", type=int, default=EXPECT_RECORDS_DEFAULT)
    parser.add_argument("--child-job", type=Path)
    args =parser.parse_args(argv)

    if args.child_job is not None:
        try:
            return run_child_job(args.child_job)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))

    if args.run_dir is None:
        parser.error("--run-dir is required for parent runs")

    ws = find_workspace()
    try:
        run_dir = validate_run_dir(ws, args.run_dir)
    except (OSError, ValueError) as exc:
        parser.error('run-dir rejected: %s' % exc)

    if not 1 <= args.chunk_size <= MAX_CHUNK:
        parser.error("--chunk-size must be within 1..%d" % MAX_CHUNK)
    if args.concurrency < 1:
        parser.error("--concurrency must be >= 1")
    if args.expect_tiers < 0 or args.expect_records < 0:
        parser.error("expectation counts must be non-negative")
    if args.stage in ("bulk", "all") and not (args.lpk or args.tier_manifest):
        parser.error("bulk stage requires --tier-manifest or --lpk name=path")

    # ---- 来源校验：module / fixture / 原 EXE（默认路径时强校验 SHA256）
    module_path = Path(args.module) if args.module else MODULE_TJS_DEFAULT
    fixture_path = Path(args.fixture) if args.fixture else FIXTURE_TJS_DEFAULT
    exe_path = Path(args.exe) if args.exe else ORIGINAL_EXE_DEFAULT
    for path, label in ((module_path, "module"), (fixture_path, "fixture"),
                        (exe_path, "exe")):
        if not Path(path).is_file():
            parser.error("missing %s: %s" % (label, path))
    if args.exe is None:
        digest = sha256_file(exe_path)
        if digest != ORIGINAL_EXE_SHA256:
            parser.error("original EXE SHA256 mismatch: " + digest)

    if args.stage in ("io", "bulk", "all"):
        arches = [a for a in args.arch.split(",") if a]
        if not arches:
            parser.error("--arch must list at least one architecture")
        for arch in arches:
            if arch not in ("32", "64"):
                parser.error("unsupported arch: %r" % arch)
            engine = args.engine32 if arch == "32" else args.engine64
            if not engine or not Path(engine).is_file():
                parser.error("missing target engine for arch %s" % arch)

    return run_parent(args, ws, run_dir)


if __name__ == "__main__":
    sys.exit(main())
