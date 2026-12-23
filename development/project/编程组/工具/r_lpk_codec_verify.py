#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""r_lpk_codec_verify.py —— R LPK 解码 / 恢复块独立验证器（ISSUE-20261011-02）。

验证对象
  * 生产模块  工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/R/r_lpk_codec.tjs
               RLPKDecode  = 原 0x004b0c80
               RLPKRestore = 原 0x0049159b .. 0x0049162f
  * 独立夹具  子代理工作区/ISSUE-20261011-02/r-lpk-reader-decoder-20261018/r_lpk_codec_fixture.tjs

验证口径
  1) smallIO：每个小用例由**原 CPU** 跑出有序读写事件（宽度 1/4 与顺序）与终态，
     目标 TJS 必须逐事件、逐字节、逐返回值相同；含 长度0 / NULL 输出 / allocFlag 低 BYTE /
     malloc 失败 / 环窗 4113 字节清零 / 最后 byte 不写环窗 / literal / backref / wrap / overlap。
  2) fullbytes：真实 SCRIPT 全 446 条；444 条经原 4b0c80、全 446 经原 49159b..49162f，
     与原 CPU 结果及既有源文件（工程/我们没有翅膀R/语料/R版SCRIPT）逐字节相同；
     目标 TJS 在 tvpwin32 / tvpwin64 上对全部 446 条逐字节复现（分块进程，60 秒/进程）。
  3) 期望值全部来自原 CPU + 既有源文件交叉；Python 侧不做解码重写当 oracle。

所有输出只写 --run-dir；原 EXE/DLL 只在 Unicorn 内执行，从不 OS 装载。

用法
  python -X utf8 -B 工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/工具/r_lpk_codec_verify.py \
      --run-dir 临时/ISSUE-20261011-02/r-lpk-codec-verify-01 --concurrency 4 --files-per-job 8
"""
import argparse
import hashlib
import json
import os
import re
import stat
import struct
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------
EXE_REL = "备份/我们没有翅膀R-安装介质/SET_UP/ORETUBAR.EXE"
EXE_SHA256 = "b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33"
LPK_REL = "备份/我们没有翅膀R-安装介质/SET_UP/SCRIPT.LPK"
SRC_REL = "工程/我们没有翅膀R/语料/R版SCRIPT"
MODULE_REL = "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/原作忠实层/R/r_lpk_codec.tjs"
FIXTURE_REL = "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/演出链路/R_TJSLPK解码与完整读取证据_20261018/fixtures/r_lpk_codec_fixture.tjs"
TOOL_REL = "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/工具"
ENGINE_REL = "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/反向"  # 仅用于提示，不读取
DEFAULT_ENGINE32 = "工具/krkrz/krkrz_20171225/tvpwin32.exe"
DEFAULT_ENGINE64 = "工具/krkrz/krkrz_20171225/tvpwin64.exe"

MALLOC_ENTRY = 0x0050577F
DECODE_ENTRY = 0x004B0C80
RESTORE_ENTRY = 0x0049159B
RESTORE_UNTIL = 0x0049162F

GUARD = 128
DEC_BASE = 0x001006000  # decoder 对象
DEC_LEN = 0x1100
OBJ_BASE = 0x001008000  # 恢复块对象
SLOT_ADDR = 0x00100D200  # outSlot DWORD
FRAME = 0x00100D800  # 恢复块显式 EBP（独立数值探针；避开 ESP0 栈与 DEC1006000/OBJ1008000/SLOT100d200）
SRC_BASE = 0x003000080
OUT_BASE = 0x004000080
MALLOC_BASE = 0x005000080
TAIL_SRC = 0x003200080
ESP0 = 0x002008000
SENTINEL = 0x00200F000
STACK_LO = 0x001F00000
STACK_HI = 0x002000000

REQUIRED = {
    "len0": ["dec-len0"],
    "null_output": ["dec-null-out"],
    "allocflag_low_byte": ["dec-alloc-high", "dec-malloc-ok"],
    "malloc_failure": ["dec-malloc-fail"],
    "ring_init_4113": ["dec-ring-init"],
    "last_byte_no_ring_write": ["dec-ring-init", "dec-lit3"],
    "literal": ["dec-lit3"],
    "backref": ["dec-match-far", "dec-match-overlap"],
    "wrap": ["dec-wrap"],
    "overlap": ["dec-match-overlap", "dec-wrap"],
    "restore_nibble": ["res-nibble"],
    "restore_keyrot": ["res-keyrot", "res-keyrot-clamp"],
    "restore_tail_copy": ["res-tail"],
    "restore_skip": ["res-flag0"],
    "restore_all_blocks": ["res-all"],
}

# ---------------------------------------------------------------------------
# 路径守卫（对齐 .codex/agents/run-editor-easy.py::workspace_path 的契约：
# 工作区相对、拒绝 reparse/symlink 祖先、拒绝 C:/D:/temp，永不写工作区外）
# ---------------------------------------------------------------------------
def _raw_abs(value):
    return Path(os.path.abspath(os.fspath(value)))


def no_reparse(path):
    raw = _raw_abs(path)
    for q in list(raw.parents)[::-1] + [raw]:
        try:
            st = os.lstat(q)
        except OSError:
            continue
        if stat.S_ISLNK(st.st_mode) or (getattr(st, "st_file_attributes", 0) & 0x400):
            raise ValueError("reparse/symlink path rejected: %s" % q)
    return raw


def workspace_root():
    here = _raw_abs(__file__)
    for cand in here.parents:
        if (cand / "AGENTS.md").is_file() and (cand / "Galgame.md").is_file():
            if cand.name.casefold() != "galgame":
                raise ValueError("workspace folder must be named Galgame: %s" % cand)
            return Path(os.path.realpath(cand))
    raise ValueError("workspace root (AGENTS.md + Galgame.md) not found above %s" % here)


WORKSPACE = workspace_root()


def workspace_path(value, *, file=False, directory=False):
    """局部镜像：语义同 .codex/agents/run-editor-easy.py::workspace_path。"""
    p = Path(os.fspath(value))
    if not p.is_absolute():
        p = WORKSPACE / p
    raw = no_reparse(p)
    resolved = Path(os.path.realpath(raw))
    if not (resolved == WORKSPACE or WORKSPACE in resolved.parents):
        raise ValueError("path outside the workspace: %s" % value)
    drive = os.path.splitdrive(str(resolved))[0].casefold()
    if drive in ("c:", "d:"):
        raise ValueError("C:/D: paths are never allowed: %s" % value)
    if file and not resolved.is_file():
        raise ValueError("missing file: %s" % value)
    if directory and not resolved.is_dir():
        raise ValueError("missing directory: %s" % value)
    return resolved


def prepare_run_dir(value):
    raw = no_reparse(Path(os.fspath(value)))
    resolved = Path(os.path.realpath(raw))
    if not (WORKSPACE in resolved.parents):
        raise ValueError("run-dir must be inside the workspace: %s" % value)
    rel = resolved.relative_to(WORKSPACE).parts
    if not rel or rel[0] not in ("临时", "子代理工作区"):
        raise ValueError("run-dir must be under 临时/ or 子代理工作区/: %s" % value)
    for part in rel:
        if part.casefold() in ("temp", "tmp"):
            raise ValueError("temp directories are not allowed in run-dir: %s" % value)
    if resolved.exists():
        raise ValueError("run-dir already exists; choose a fresh directory: %s" % value)
    return resolved


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    return sha256_bytes(Path(path).read_bytes())


def rollup(rows, key):
    h = hashlib.sha256()
    for row in rows:
        h.update(("%s:%s\n" % (row["name"], row[key])).encode("utf-8"))
    return h.hexdigest()


def compact_events(events):
    out = []
    for op, addr, size, value in events:
        if out:
            last = out[-1]
            if (last[0] == op and last[2] == size and last[4] == value
                    and last[1] + last[3] * size == addr):
                last[3] += 1
                continue
        out.append([op, addr, size, 1, value])
    return out


def runs_of(data, base):
    runs = []
    i = 0
    n = len(data)
    while i < n:
        j = i
        while j < n and data[j] == data[i]:
            j += 1
        runs.append([base + i, j - i, data[i]])
        i = j
    return runs


def tjs_ints(values, per_line=32):
    parts = [str(int(v)) for v in values]
    lines = [",".join(parts[i:i + per_line]) for i in range(0, len(parts), per_line)]
    return "[" + ",\n".join(lines) + "]"


def tjs_region(region):
    writes = ",".join("[%d,%d,%d]" % (a, v & 0xFFFFFFFF, s) for a, v, s in region["writes"])
    return ("%%[ base: %d, fill: %d, len: %d, at: %d, data: %s, writes: [%s] ]"
            % (region["base"], region["fill"], region["len"], region["at"],
               tjs_ints(region["data"]), writes))


def align_up(value, align=0x1000):
    return (int(value) + align - 1) // align * align


# ---------------------------------------------------------------------------
# 原 CPU 侧：一件 Unicorn + 区域布置 + 受控 malloc 拦截 + 有序事件记录
# ---------------------------------------------------------------------------
class OriginalCodec(object):
    def __init__(self, exe_path, max_src, max_out):
        import unicorn
        from unicorn import x86_const
        from pe_min import PE
        from lucifen_vm_micro import map_pe
        self.unicorn = unicorn
        self.pe = PE(str(exe_path))
        self.uc = map_pe(self.pe)
        src_len = GUARD * 2 + max(int(max_src), int(max_out)) + 0x1000
        out_len = GUARD * 2 + int(max_out) + 0x1000
        self.uc.mem_map(STACK_LO, align_up(STACK_HI - STACK_LO), unicorn.UC_PROT_ALL)
        self.uc.mem_map(SRC_BASE - GUARD - 0x1000, align_up(src_len + 0x2000), unicorn.UC_PROT_ALL)
        self.uc.mem_map(OUT_BASE - GUARD - 0x1000, align_up(out_len + 0x2000), unicorn.UC_PROT_ALL)
        self.uc.mem_map(MALLOC_BASE - GUARD - 0x1000, align_up(out_len + 0x2000), unicorn.UC_PROT_ALL)
        self.uc.mem_map(TAIL_SRC - GUARD - 0x1000, align_up(0x1000 + GUARD * 2 + 0x2000), unicorn.UC_PROT_ALL)
        self.image0 = bytes(self.uc.mem_read(self.pe.image_base, self.pe.size_image))
        self.watch = []
        self.events = []
        self.invokes = []
        self.record = False
        self.malloc_queue = []
        self.hook_code = self.uc.hook_add(unicorn.UC_HOOK_CODE, self._on_code,
                                          begin=MALLOC_ENTRY, end=MALLOC_ENTRY)
        self.hook_read = self.uc.hook_add(unicorn.UC_HOOK_MEM_READ, self._on_read)
        self.hook_write = self.uc.hook_add(unicorn.UC_HOOK_MEM_WRITE, self._on_write)

    # -- hooks ---------------------------------------------------------------
    def _on_code(self, uc, address, size, user):
        if address == MALLOC_ENTRY:
            uc.emu_stop()

    def _watched(self, addr, size):
        end = addr + size
        for lo, hi in self.watch:
            if addr >= lo and end <= hi:
                return True
        return False

    def _on_read(self, uc, access, address, size, value, user):
        if self.record and size in (1, 4) and self._watched(address, size):
            raw = bytes(uc.mem_read(address, size))
            read_value = int.from_bytes(raw, "little")
            self.events.append(("rb" if size == 1 else "rd", address, size, read_value & 0xFFFFFFFF))

    def _on_write(self, uc, access, address, size, value, user):
        if self.record and size in (1, 4) and self._watched(address, size):
            self.events.append(("wb" if size == 1 else "wr", address, size, value & 0xFFFFFFFF))

    # -- helpers -------------------------------------------------------------
    def image_unchanged(self):
        return bytes(self.uc.mem_read(self.pe.image_base, self.pe.size_image)) == self.image0

    def setup_regions(self, regions, record):
        self.events = []
        self.invokes = []
        self.record = bool(record)
        self.watch = []
        for r in regions:
            self.uc.mem_write(r["base"], bytes([r["fill"]] * r["len"]))
            if r["data"]:
                self.uc.mem_write(r["at"], bytes(r["data"]))
            for addr, value, size in r["writes"]:
                self.uc.mem_write(addr, (value & 0xFFFFFFFF).to_bytes(4, "little")[:size])
            self.watch.append((r["base"], r["base"] + r["len"]))

    def guards_ok(self, regions):
        for r in regions:
            data = bytes(self.uc.mem_read(r["base"], r["len"]))
            guard = bytes([r["fill"]])
            if data[:GUARD] != guard * GUARD:
                return False
            if data[r["len"] - GUARD:] != guard * GUARD:
                return False
        return True

    def _u32(self, addr):
        return struct.unpack("<I", self.uc.mem_read(addr, 4))[0]

    def _drive(self, entry, obj, args, count, malloc_results):
        """受控驱动：0x50577f（malloc）在受控边界停住并注入返回值，其余原码照跑。"""
        from unicorn import x86_const
        uc = self.uc
        payload = struct.pack("<I", SENTINEL) + b"".join(struct.pack("<I", a & 0xFFFFFFFF) for a in args)
        uc.mem_write(ESP0, payload)
        uc.reg_write(x86_const.UC_X86_REG_ESP, ESP0)
        uc.reg_write(x86_const.UC_X86_REG_ECX, obj)
        self.malloc_queue = list(malloc_results)
        eip = entry
        while True:
            if eip == MALLOC_ENTRY:
                esp = uc.reg_read(x86_const.UC_X86_REG_ESP)
                ret = self._u32(esp)
                size = self._u32(esp + 4)
                if not self.malloc_queue:
                    raise RuntimeError("unexpected malloc at 0x50577f")
                value = self.malloc_queue.pop(0) & 0xFFFFFFFF
                self.invokes.append([MALLOC_ENTRY, 0, [size], value])
                uc.reg_write(x86_const.UC_X86_REG_EAX, value)
                uc.reg_write(x86_const.UC_X86_REG_ESP, (esp + 4) & 0xFFFFFFFF)
                eip = ret
                continue
            uc.emu_start(eip, SENTINEL, count=count, timeout=0)
            eip = uc.reg_read(x86_const.UC_X86_REG_EIP)
            if eip == SENTINEL:
                break
            if eip != MALLOC_ENTRY:
                raise RuntimeError("codec run stopped unexpectedly at 0x%08x" % eip)
        esp = uc.reg_read(x86_const.UC_X86_REG_ESP)
        if esp != ESP0 + 4 + 4 * len(args):
            raise RuntimeError("thiscall stack not balanced: esp=0x%08x" % esp)
        if self.malloc_queue:
            raise RuntimeError("malloc results left over: %r" % self.malloc_queue)
        return uc.reg_read(x86_const.UC_X86_REG_EAX) & 0xFFFFFFFF

    def call_decoder(self, source, slot, out_len, alloc_flag, malloc_results=None):
        args = [source, slot, out_len & 0xFFFFFFFF, alloc_flag & 0xFFFFFFFF]
        count = (out_len & 0xFFFFFFFF) * 64 + 0x10000
        if not malloc_results:
            from lucifen_thiscall_probe import invoke_thiscall_args
            return invoke_thiscall_args(self.uc, DECODE_ENTRY, DEC_BASE, args,
                                        count=count, timeout=0, esp0=ESP0, sentinel=SENTINEL)
        return self._drive(DECODE_ENTRY, DEC_BASE, args, count, malloc_results)

    def call_restore(self, base, payload_start, count, frame):
        from unicorn import x86_const
        uc = self.uc
        uc.reg_write(x86_const.UC_X86_REG_EBP, frame)
        uc.reg_write(x86_const.UC_X86_REG_ESI, count & 0xFFFFFFFF)
        uc.reg_write(x86_const.UC_X86_REG_EDI, OBJ_BASE)
        uc.reg_write(x86_const.UC_X86_REG_EBX, base & 0xFFFFFFFF)
        uc.reg_write(x86_const.UC_X86_REG_ECX, payload_start & 0xFFFFFFFF)
        budget = (count & 0xFFFFFFFF) * 32 + 0x10000
        uc.emu_start(RESTORE_ENTRY, RESTORE_UNTIL, count=budget, timeout=0)
        if uc.reg_read(x86_const.UC_X86_REG_EIP) != RESTORE_UNTIL:
            raise RuntimeError("restore block did not stop at 0x49162f")
        return 0

    def read(self, addr, size):
        return bytes(self.uc.mem_read(addr, size))

    def write(self, addr, data):
        self.uc.mem_write(addr, bytes(data))


# ---------------------------------------------------------------------------
# smallIO 用例构造（区域 / 调用 / 期望事后由原 CPU 填充）
# ---------------------------------------------------------------------------
def region(base_data, fill, size, at=None, data=b"", writes=None):
    return {
        "base": base_data - GUARD,
        "fill": fill,
        "len": GUARD * 2 + size,
        "at": base_data if at is None else at,
        "data": list(data),
        "writes": list(writes or []),
    }


def decode_case(cid, source, out_len, alloc_flag, slot_value, dest, out_size,
                malloc=None, tags=""):
    regions = [
        region(DEC_BASE, 0xD5, DEC_LEN),
        region(SRC_BASE, 0xA5, max(1, len(source)), data=source),
        region(SLOT_ADDR, 0xA5, 4, writes=[(SLOT_ADDR, slot_value, 4)]),
    ]
    if out_size > 0:
        regions.append(region(dest, 0xA5, out_size))
    return {
        "id": cid, "mode": "decode", "record": 1, "tags": tags, "regions": regions,
        "call": {"kind": "decode", "decoder": DEC_BASE, "source": SRC_BASE, "slot": SLOT_ADDR,
                 "outLen": out_len, "allocFlag": alloc_flag, "dest": dest,
                 "malloc": list(malloc or [])},
    }


def restore_case(cid, base_bytes, count, entry_flag, flag2, key, tail_src, dest_size, tags=""):
    tail = len(tail_src or b"")
    regions = [
        region(OBJ_BASE, 0xA5, 0x40, writes=[(OBJ_BASE + 0xE, flag2, 1), (OBJ_BASE + 0x14, key, 4),
                                             (OBJ_BASE + 0x25, tail, 1), (OBJ_BASE + 0x28, TAIL_SRC, 4)]),
        region(TAIL_SRC, 0xA5, max(1, tail), data=tail_src or b""),
        region(SRC_BASE, 0xA5, max(1, len(base_bytes)), data=base_bytes),
        region(OUT_BASE, 0xA5, max(1, dest_size)),
        region(FRAME - 0x20, 0xA5, 0x40, writes=[(FRAME + 0xF, entry_flag, 1), (FRAME - 8, 0x11111111, 4),
                                                 (FRAME - 4, SRC_BASE, 4), (FRAME - 0x10, 0x22222222, 4),
                                                 (FRAME - 0x14, 0x33333333, 4), (FRAME + 0x10, OUT_BASE, 4),
                                                 (FRAME + 0x14, 0, 4), (FRAME + 0x18, 0, 4)]),
    ]
    return {
        "id": cid, "mode": "restore", "record": 1, "tags": tags, "regions": regions,
        "call": {"kind": "restore", "base": OUT_BASE, "dest": SRC_BASE, "count": count, "frame": FRAME},
    }


def build_smallio_cases():
    cases = []
    cases.append(decode_case("dec-len0", b"", 0, 0, OUT_BASE, OUT_BASE, 0, tags="len0"))
    cases.append(decode_case("dec-null-out", b"\x07ABCD", 4, 0, 0, OUT_BASE, 4, tags="null_output"))
    cases.append(decode_case("dec-alloc-high", b"\x0fABCD", 4, 0x100, OUT_BASE, OUT_BASE, 4,
                             tags="allocflag_low_byte"))
    cases.append(decode_case("dec-malloc-ok", b"\x0fEFGH", 4, 0x01, 0xDEADBEEF, MALLOC_BASE, 4,
                             malloc=[MALLOC_BASE], tags="allocflag_low_byte"))
    cases.append(decode_case("dec-malloc-fail", b"\x0fIJKL", 4, 0x01, 0xDEADBEEF, OUT_BASE, 0,
                             malloc=[0], tags="malloc_failure"))
    cases.append(decode_case("dec-ring-init", b"\x01Z", 1, 0, OUT_BASE, OUT_BASE, 1,
                             tags="ring_init_4113,last_byte_no_ring_write"))
    cases.append(decode_case("dec-lit3", b"\x07ABC", 3, 0, OUT_BASE, OUT_BASE, 3,
                             tags="literal,last_byte_no_ring_write"))
    # 字面 'A' + 回引(pos=0xfee, len3) -> "ABABA"（读写指针同步推进 = overlap 复制）
    cases.append(decode_case("dec-match-overlap", b"\x03AB\xee\xf0", 5, 0, OUT_BASE, OUT_BASE, 5,
                             tags="backref,overlap"))
    # 8 字面 'A'..'H' + 回引(pos=0xfee, len5) -> "ABCDE"（非重叠前向回引）
    cases.append(decode_case("dec-match-far", b"\xffABCDEFGH\x00\xee\xf2", 13, 0, OUT_BASE, OUT_BASE, 13,
                             tags="backref"))
    # 20 字面 + 回引(pos=0xfff, len3)：读索引 (1+0xfff)&0xfff 回绕到 0，写索引回绕
    wrap_stream = (b"\xffABCDEFGH" + b"\xffIJKLMNOP" + b"\x0fQRST" + b"\xff\xf0")
    cases.append(decode_case("dec-wrap", wrap_stream, 23, 0, OUT_BASE, OUT_BASE, 23,
                             tags="wrap,backref,overlap"))

    cases.append(restore_case("res-flag0", b"\x00\x01\x02\x03\x04\x05\x06\x07", 8, 0, 0, 0, b"", 8,
                              tags="restore_skip"))
    cases.append(restore_case("res-nibble", b"\x00\x11\x22\x33\x44\x55\x66\x77", 8, 1, 0, 0, b"", 8,
                              tags="restore_nibble"))
    cases.append(restore_case("res-keyrot", bytes(range(0x100)), 0x100, 0, 1, 0x12345678, b"", 0x100,
                              tags="restore_keyrot"))
    cases.append(restore_case("res-keyrot-clamp", bytes(range(0x100)) * 4, 0x400, 0, 1, 0x9ABCDEF0, b"", 0x100,
                              tags="restore_keyrot"))
    cases.append(restore_case("res-tail", b"\x00\x01\x02\x03", 0, 0, 0, 0,
                              b"\xa1\xb2\xc3\xd4\xe5\xf6\x07", 8, tags="restore_tail_copy"))
    cases.append(restore_case("res-all", bytes(range(0x20)), 0x20, 1, 1, 0x0F1E2D3C,
                              b"\x10\x20\x30\x40\x50", 0x20, tags="restore_all_blocks"))
    return cases


def run_smallio_original(codec, cases):
    out = []
    for case in cases:
        regions = case["regions"]
        codec.setup_regions(regions, record=True)
        call = case["call"]
        if call["kind"] == "decode":
            ret = codec.call_decoder(call["source"], call["slot"], call["outLen"],
                                     call["allocFlag"], call["malloc"])
        else:
            ret = codec.call_restore(call["base"], call["dest"], call["count"], call["frame"])
        events = compact_events(codec.events)
        final = []
        for r in regions:
            final.extend(runs_of(codec.read(r["base"], r["len"]), r["base"]))
        guards = []
        for r in regions:
            guards.append([r["base"], GUARD, r["fill"]])
            guards.append([r["base"] + r["len"] - GUARD, GUARD, r["fill"]])
        if not codec.guards_ok(regions):
            raise RuntimeError("original CPU touched a guard zone in %s" % case["id"])
        if not codec.image_unchanged():
            raise RuntimeError("original image changed during %s" % case["id"])
        invokes = [[MALLOC_ENTRY, 0, list(a), v] for a, v in
                   [(item[2] if isinstance(item, (list, tuple)) else 0) for item in []]] or []
        invokes = [[e[0], e[1], list(e[2]), e[3]] for e in codec.invokes]
        out.append({"case": case, "events": events, "final": final, "guards": guards,
                    "ret": ret, "invokes": invokes})
    return out


# ---------------------------------------------------------------------------
# 全量语料：原 CPU 解码 + 既有源文件交叉
# ---------------------------------------------------------------------------
def run_corpus(codec, lp, src_dir):
    mm = lp["mm"]
    rows = []
    names = sorted(lp["ents"].keys())
    for name in names:
        ent = lp["ents"][name]
        stored_size = int(ent["sc"])
        decoded_size = int(ent["so"] or 0)
        offset = int(ent["off"])
        eflags = int(ent["eflags"])
        stored = bytes(mm[offset:offset + stored_size])
        out_size = decoded_size if decoded_size else stored_size
        known = src_dir / name
        if not known.is_file():
            raise RuntimeError("missing established source file for entry %s" % name)
        expect = known.read_bytes()
        if len(expect) != out_size:
            raise RuntimeError("established source size mismatch for %s" % name)
        regions = [
            region(SRC_BASE, 0xA5, out_size if out_size > stored_size else stored_size, data=stored),
            region(OUT_BASE, 0x00, out_size),
            region(DEC_BASE, 0xD5, DEC_LEN),
            region(SLOT_ADDR, 0xA5, 4, writes=[(SLOT_ADDR, OUT_BASE, 4)]),
            region(OBJ_BASE, 0xA5, 0x40, writes=[(OBJ_BASE + 0xE, 1, 1), (OBJ_BASE + 0x14, lp["k1"], 4),
                                                 (OBJ_BASE + 0x25, 0, 1), (OBJ_BASE + 0x28, 0, 4)]),
            region(FRAME - 0x20, 0xA5, 0x40, writes=[(FRAME + 0xF, eflags, 1), (FRAME - 4, OUT_BASE, 4),
                                                     (FRAME + 0x10, OUT_BASE, 4), (FRAME + 0x14, 0, 4),
                                                     (FRAME + 0x18, 0, 4)]),
        ]
        codec.setup_regions(regions, record=False)
        if decoded_size:
            ret = codec.call_decoder(SRC_BASE, SLOT_ADDR, decoded_size, 0)
            if ret != 0:
                raise RuntimeError("original 4b0c80 failed (%d) for %s" % (ret, name))
            native = codec.read(OUT_BASE, out_size)
        else:
            codec.write(OUT_BASE, stored)
            native = stored
        ret2 = codec.call_restore(OUT_BASE, OUT_BASE, out_size, FRAME)
        if ret2 != 0:
            raise RuntimeError("original 49159b block failed (%d) for %s" % (ret2, name))
        plain = codec.read(OUT_BASE, out_size)
        if plain != expect:
            raise RuntimeError("original CPU plaintext != established source for %s" % name)
        if not codec.guards_ok(regions):
            raise RuntimeError("original CPU touched a guard zone in %s" % name)
        rows.append({
            "name": name,
            "stored_size": stored_size,
            "decoded_size": out_size,
            "compressed": 1 if decoded_size else 0,
            "entry_flag": eflags,
            "stored_sha256": sha256_bytes(stored),
            "native_lzss_sha256": sha256_bytes(native),
            "native_plaintext_sha256": sha256_bytes(plain),
            "established_source_sha256": sha256_bytes(expect),
            "stored": stored,
            "expect": expect,
        })
    return rows


# ---------------------------------------------------------------------------
# job 生成 / 启动 / 判读
# ---------------------------------------------------------------------------
def smallio_job_tjs(job_id, nonce, results):
    lines = ['global.RLPKMode = "smallIO";',
             'global.RLPKNonce = "%s";' % nonce,
             'global.RLPKJob = [];']
    for item in results:
        case = item["case"]
        lines.append("global.RLPKJob.add(%%[ id: \"%s\", mode: \"%s\", record: 1,"
                     % (case["id"], case["mode"]))
        lines.append("  regions: [")
        lines.append(",\n".join(tjs_region(r) for r in case["regions"]))
        lines.append("],")
        if case["mode"] == "decode":
            if case["call"]["dest"] == MALLOC_BASE:
                pass
        lines.append("  invokes: [%s]," % ",\n".join(
            "[%d,%d,%s,%d]" % (e[0], e[1], tjs_ints(e[2]), e[3]) for e in item["invokes"]))
        lines.append("  events: [%s]," % ",\n".join(
            "[\"%s\",%d,%d,%d,%d]" % (e[0], e[1], e[2], e[3], e[4]) for e in item["events"]))
        lines.append("  final: [%s]," % ",\n".join(
            "[%d,%d,%d]" % (r[0], r[1], r[2]) for r in item["final"]))
        lines.append("  guards: [%s]," % ",\n".join(
            "[%d,%d,%d]" % (g[0], g[1], g[2]) for g in item["guards"]))
        if case["mode"] == "decode":
            call = case["call"]
            lines.append("  decoder: %d, source: %d, slot: %d, outLen: %d, allocFlag: %d,"
                         % (DEC_BASE, SRC_BASE, SLOT_ADDR, call["outLen"], call["allocFlag"]))
        else:
            call = case["call"]
            lines.append("  obj: %d, base: %d, dest: %d, count: %d, frame: %d,"
                         % (OBJ_BASE, call["base"], call["dest"], call["count"], call["frame"]))
        lines.append("  ret: %d ]);" % item["ret"])
    return "\n".join(lines) + "\n"


def full_job_tjs(job_id, nonce, rows):
    lines = ['global.RLPKMode = "fullbytes";',
             'global.RLPKNonce = "%s";' % nonce,
             'global.RLPKJob = [];']
    for row in rows:
        lines.append("global.RLPKJob.add(%[")
        lines.append('  id: "%s", mode: "full", record: 0,' % row["name"])
        lines.append("  compressed: %d, outLen: %d, dest: %d, source: %d, slot: %d, decoder: %d, obj: %d, frame: %d,"
                     % (row["compressed"], row["decoded_size"], OUT_BASE, SRC_BASE, SLOT_ADDR,
                        DEC_BASE, OBJ_BASE, FRAME))
        regions = [
                         region(SRC_BASE, 0xA5, max(1, row["stored_size"]), data=row["stored"]),
                         region(OUT_BASE, 0x00, row["decoded_size"]),
                         region(DEC_BASE, 0xD5, DEC_LEN),
                         region(SLOT_ADDR, 0xA5, 4, writes=[(SLOT_ADDR, OUT_BASE, 4)]),
                         region(OBJ_BASE, 0xA5, 0x40, writes=[(OBJ_BASE + 0xE, 1, 1),
                                                                         (OBJ_BASE + 0x14, row["key"], 4),
                                                                         (OBJ_BASE + 0x25, 0, 1),
                                                                         (OBJ_BASE + 0x28, 0, 4)]),
                         region(FRAME - 0x20, 0xA5, 0x40, writes=[(FRAME + 0xF, row["entry_flag"], 1),
                                                                            (FRAME - 4, OUT_BASE, 4),
                                                                            (FRAME + 0x10, OUT_BASE, 4),
                                                                            (FRAME + 0x14, 0, 4),
                                                                            (FRAME + 0x18, 0, 4)]),
        ]
        lines.append("  regions: [" + ",\n".join(tjs_region(r) for r in regions) + "],")
        lines.append("  invokes: [], events: [], final: [],")
        guards = []
        for r in regions:
            guards.append([r["base"], GUARD, r["fill"]])
            guards.append([r["base"] + r["len"] - GUARD, GUARD, r["fill"]])
        lines.append("  guards: [%s]," % ",\n".join(
            "[%d,%d,%d]" % (g[0], g[1], g[2]) for g in guards))
        lines.append("  expect: %s," % tjs_ints(row["expect"]))
        lines.append("  ret: 0 ]);")
    return "\n".join(lines) + "\n"


def decode_console(raw):
    if raw.startswith(b"\xff\xfe"):
        return raw.decode("utf-16", errors="replace")
    return raw.decode("utf-16-le", errors="replace")


def judge_job(log_text, process, job, fresh):
    nonce = job["nonce"]
    errors = []
    if process.get("launch_error"):
        errors.append("launch_error")
    if process.get("timed_out"):
        errors.append("timeout")
    if process.get("returncode") != 0:
        errors.append("engine_exit_%s" % process.get("returncode"))
    if not process.get("cleanup_ok"):
        errors.append("process_cleanup_failed")
    if not fresh:
        errors.append("stale_or_missing_console_log")
    if log_text.count("C0_BEGIN " + nonce) != 1:
        errors.append("fresh_begin_missing_or_duplicated")
    verdict = re.findall(r"C0_VERDICT " + re.escape(nonce) + r" (PASS|FAIL) (\d+)/(\d+)", log_text)
    if len(verdict) != 1:
        errors.append("verdict_missing_or_duplicated")
    else:
        word, passed, total = verdict[0]
        if int(total) != job["cases"] or int(passed) != job["cases"] or word != "PASS":
            errors.append("verdict_%s_%s/%s" % (word, passed, total))
    lines = re.findall(r"C0_CASE " + re.escape(nonce) + r" (\S+) (PASS|FAIL)([^\r\n]*)", log_text)
    if len(lines) != job["cases"]:
        errors.append("case_lines_%d_of_%d" % (len(lines), job["cases"]))
    bad = [row[0] + row[2].strip() for row in lines if row[1] != "PASS"]
    if bad:
        errors.append("case_failed:" + ";".join(bad[:3]))
    if re.search(r"C0_EXCEPTION|exception\s+occur|syntax error|\u672a\u627e\u5230 Member", log_text, re.I):
        errors.append("exception_in_console")
    return {"status": "PASS" if not errors else "FAIL", "errors": errors, "cases": len(lines)}


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main(argv=None):
    parser = argparse.ArgumentParser(description="R LPK codec verifier (4b0c80 / 49159b..49162f)")
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--files-per-job", type=int, default=8)
    parser.add_argument("--max-job-bytes", type=int, default=768 * 1024)
    parser.add_argument("--arch", choices=("32", "64", "both"), default="both")
    parser.add_argument("--engine32", default=DEFAULT_ENGINE32)
    parser.add_argument("--engine64", default=DEFAULT_ENGINE64)
    parser.add_argument("--module", default=MODULE_REL)
    parser.add_argument("--fixture", default=FIXTURE_REL)
    parser.add_argument("--only", choices=("all", "smallio", "full"), default="all")
    args = parser.parse_args(argv)

    if args.concurrency < 1 or args.files_per_job < 1 or args.max_job_bytes < 4096:
        print(json.dumps({"status": "REJECTED", "error": "bad numeric option"}))
        return 2
    try:
        run_dir = prepare_run_dir(args.run_dir)
        paths = {
            "exe": workspace_path(EXE_REL, file=True),
            "lpk": workspace_path(LPK_REL, file=True),
            "src": workspace_path(SRC_REL, directory=True),
            "module": workspace_path(args.module, file=True),
            "fixture": workspace_path(args.fixture, file=True),
        }
        arch_list = ("32", "64") if args.arch == "both" else (args.arch,)
        engines = {}
        for arch in arch_list:
            engines[arch] = workspace_path(args.engine32 if arch == "32" else args.engine64, file=True)
    except (ValueError, OSError) as exc:
        print(json.dumps({"status": "REJECTED", "error": str(exc)}, ensure_ascii=False))
        return 2

    if sha256_file(paths["exe"]) != EXE_SHA256:
        print(json.dumps({"status": "REJECTED", "error": "original EXE sha256 mismatch"}))
        return 2

    run_dir.mkdir(parents=True)
    (run_dir / "jobs").mkdir()
    (run_dir / "evidence").mkdir()

    g = WORKSPACE / "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组"
    sys.path[:0] = [str(g / "工具"), str(g / "逆向引擎"),
                    str(WORKSPACE / "工具/unicorn-2.1.4-py314"),
                    str(WORKSPACE / "工程/我们没有翅膀R/工具")]
    import lpk_media as lpk
    import performance_runtime as perf

    report = {
        "schema": "r-lpk-codec-verify/1",
        "issue": "ISSUE-20261011-02",
        "partial": args.only != "all",
        "run_dir": str(run_dir.relative_to(WORKSPACE)),
        "original_exe": {"path": EXE_REL, "sha256": EXE_SHA256},
        "sources": {
            "module": {"path": paths["module"].relative_to(WORKSPACE).as_posix(),
                       "sha256": sha256_file(paths["module"])},
            "fixture": {"path": paths["fixture"].relative_to(WORKSPACE).as_posix(),
                        "sha256": sha256_file(paths["fixture"])},
            "verifier": {"path": os.path.relpath(__file__, str(WORKSPACE)),
                          "sha256": sha256_file(Path(__file__))},
        },
        "helpers": {name: sha256_file(g / "工具" / name)
                    for name in ("performance_runtime.py", "lucifen_vm_micro.py", "lucifen_thiscall_probe.py",
                                 "pe_min.py") if (g / "工具" / name).is_file()},
        "jobs": [],
        "arches": {},
        "unverified": [
            "0x491430 完整读取器接线（本模块只交 4b0c80 与 49159b..49162f）",
            "原 CRT 堆本体：malloc 在受控边界注入返回值，未执行真实 CRTHost/HeapAlloc 路径",
            "存档工厂/索引解密/SOB 装载与执行/画音",
            "Win7 / Win10 以外的系统与解释器未测",
            "其他归档（非 SCRIPT.LPK）与其他 LPK 版本",
        ],
    }
    if report["partial"]:
        report["unverified"].append("--only 缩小范围，本次不构成全量通过")

    src_rollup_before = None
    jobs = []

    lp = lpk.load(str(paths["lpk"]))
    try:
        entries = sorted(lp["ents"].keys())
        max_src = 1
        max_out = 1
        for name in entries:
            ent = lp["ents"][name]
            max_src = max(max_src, int(ent["sc"]))
            max_out = max(max_out, int(ent["so"] or 0) or int(ent["sc"]))
        codec = OriginalCodec(paths["exe"], max_src, max_out)
        smallio_results = run_smallio_original(codec, build_smallio_cases())
        report["smallio"] = {"cases": len(smallio_results),
                             "case_ids": [item["case"]["id"] for item in smallio_results]}
        corpus = run_corpus(codec, lp, paths["src"])
        report["lpk"] = {"path": LPK_REL, "flags": int(lp["flags"]),
                         "entries": len(entries),
                         "tob": sum(1 for n in entries if n.lower().endswith(".tob")),
                         "sob": sum(1 for n in entries if n.lower().endswith(".sob")),
                         "others": sum(1 for n in entries if not n.lower().endswith((".tob", ".sob")))}
        rows = [{k: v for k, v in row.items() if k not in ("stored", "expect")} for row in corpus]
        report["corpus"] = {
            "entries": len(rows),
            "compressed": sum(r["compressed"] for r in rows),
            "stored_bytes": sum(r["stored_size"] for r in rows),
            "decoded_bytes": sum(r["decoded_size"] for r in rows),
            "stored_rollup_sha256": rollup(rows, "stored_sha256"),
            "native_lzss_rollup_sha256": rollup(rows, "native_lzss_sha256"),
            "native_plaintext_rollup_sha256": rollup(rows, "native_plaintext_sha256"),
            "established_source_rollup_sha256": rollup(rows, "established_source_sha256"),
        }
        (run_dir / "corpus-sidecar.json").write_text(
            json.dumps({"entries": rows, "note": "数值 sidecar：名称/尺寸/SHA，不含明文与压缩块"},
                       ensure_ascii=False, indent=1), encoding="utf-8")

        # job 切块：文件中数上限 + 字节预算上限
        chunks = []
        current = []
        current_bytes = 0
        for row in corpus:
            weight = row["stored_size"] + row["decoded_size"]
            if current and (len(current) >= args.files_per_job or current_bytes + weight > args.max_job_bytes):
                chunks.append(current)
                current = []
                current_bytes = 0
            current.append(row)
            current_bytes += weight
        if current:
            chunks.append(current)

        if args.only != "full":
            nonce = uuid.uuid4().hex
            jobs.append({"id": "smallio", "kind": "smallIO", "cases": len(smallio_results),
                         "nonce": nonce, "tjs": smallio_job_tjs("smallio", nonce, smallio_results)})
        if args.only != "smallio":
            for index, chunk in enumerate(chunks):
                nonce = uuid.uuid4().hex
                for row in chunk:
                    row["key"] = int(lp["k1"])
                jobs.append({"id": "full-%03d" % index, "kind": "fullbytes", "cases": len(chunk),
                             "nonce": nonce, "tjs": full_job_tjs("full-%03d" % index, nonce, chunk)})
    finally:
        try:
            lp["mm"].close()
        finally:
            lp["f"].close()

    report["jobs_planned"] = len(jobs)
    src_rollup_before = report["corpus"]["established_source_rollup_sha256"]

    tasks = [(arch, job) for arch in arch_list for job in jobs]
    results = [None] * len(tasks)

    def worker(slot):
        arch, job = tasks[slot]
        job_dir = run_dir / "jobs" / ("%s-%s" % (job["id"], arch))
        runtime = job_dir / "runtime"
        game = runtime / "game"
        savedata = runtime / "savedata"
        evidence = job_dir / "evidence"
        for d in (game, savedata, evidence):
            d.mkdir(parents=True, exist_ok=True)
        (game / "r_lpk_codec.tjs").write_bytes(paths["module"].read_bytes())
        (game / "r_lpk_codec_fixture.tjs").write_bytes(paths["fixture"].read_bytes())
        job_nonce = uuid.uuid4().hex
        (game / "job.tjs").write_text(job["tjs"].replace(job["nonce"], job_nonce), encoding="utf-8")
        (game / "startup.tjs").write_text(
            'Debug.startLogToFile();\n'
            'try{\n'
            '    Scripts.execStorage("r_lpk_codec.tjs");\n'
            '    Scripts.execStorage("job.tjs");\n'
            '    Scripts.execStorage("r_lpk_codec_fixture.tjs");\n'
            '}catch(e){\n'
            '    Debug.message("C0_EXCEPTION ' + job_nonce + ' " + e.message);\n'
            '}\n'
            'System.exit();\n', encoding="utf-8")
        argv_run = [str(engines[arch]), str(game), "-datapath=" + str(savedata) + os.sep,
                    "-readencoding=UTF-8", "-startup=startup.tjs", "-userconf=no"]
        started = time.time_ns()
        process = perf.execute(argv_run, runtime, 60, evidence)
        log_path = savedata / "krkr.console.log"
        fresh = log_path.is_file() and log_path.stat().st_mtime_ns >= started
        raw = log_path.read_bytes() if log_path.is_file() else b""
        text = decode_console(raw)
        (evidence / "console.raw.bin").write_bytes(raw)
        (evidence / "console.utf8.txt").write_text(text, encoding="utf-8")
        proc_job = dict(job)
        proc_job["nonce"] = job_nonce
        verdict = judge_job(text, process, proc_job, fresh)
        results[slot] = {
            "id": job["id"], "arch": arch, "kind": job["kind"],
            "cases": job["cases"], "nonce": job_nonce,
            "status": verdict["status"], "errors": verdict["errors"],
            "console_sha256": sha256_bytes(raw),
            "console_fresh": bool(fresh),
            "process": {"returncode": process.get("returncode"), "timed_out": process.get("timed_out"),
                        "cleanup_ok": process.get("cleanup_ok")},
            "evidence": str(job_dir.relative_to(run_dir)),
        }

    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        list(pool.map(worker, range(len(tasks))))

    report["jobs"] = results
    for arch in arch_list:
        rows_arch = [r for r in results if r["arch"] == arch]
        report["arches"][arch] = {
            "jobs": len(rows_arch),
            "cases": sum(r["cases"] for r in rows_arch),
            "passed": all(r["status"] == "PASS" for r in rows_arch) and bool(rows_arch),
        }

    # 覆盖表：每个必需能力都必须有小用例且两架构都过
    coverage = {}
    smallio_ids = set(report.get("smallio", {}).get("case_ids", []))
    for name, ids in REQUIRED.items():
        coverage[name] = {
            "cases": ids,
            "present": all(cid in smallio_ids for cid in ids) or args.only == "full",
            "passed": all(
                any((r["kind"] == "smallIO" and r["status"] == "PASS") for r in results)
                for _ in ids),
        }
    report["coverage"] = coverage

    problems = []
    if args.only == "all":
        if report.get("corpus", {}).get("entries") != 446:
            problems.append("corpus entries != 446")
        if report.get("lpk", {}).get("tob") != 418 or report.get("lpk", {}).get("sob") != 23:
            problems.append("LPK classification != 418 TOB + 23 SOB + 5 other")
        if report.get("corpus", {}).get("compressed") != 444:
            problems.append("compressed entries != 444")
        if not all(v["present"] and v["passed"] for v in coverage.values()):
            problems.append("required coverage incomplete")
    for arch in arch_list:
        if not report["arches"][arch]["passed"]:
            problems.append("arch %s has failing jobs" % arch)
    if args.only == "all" and len(arch_list) != 2:
        problems.append("both 32 and 64 targets are required for a PASS")
    if not all(r["status"] == "PASS" for r in results) or not results:
        problems.append("job failure")
    try:
        after = hashlib.sha256()
        for row in sorted((paths["src"].iterdir()), key=lambda p: p.name):
            if row.is_file():
                after.update(("%s:%s\n" % (row.name, sha256_file(row))).encode("utf-8"))
        report["corpus"]["established_source_rollup_after"] = after.hexdigest()
        if after.hexdigest() != src_rollup_before:
            problems.append("established source files changed during verification")
    except OSError as exc:
        problems.append("source re-hash failed: %s" % exc)

    report["problems"] = problems
    report["status"] = "PARTIAL" if (report["partial"] and not problems) else ("PASS" if not problems else "FAIL")
    (run_dir / "summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"status": report["status"], "problems": problems, "run_dir": str(run_dir), "summary": str(run_dir / "summary.json")}, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
