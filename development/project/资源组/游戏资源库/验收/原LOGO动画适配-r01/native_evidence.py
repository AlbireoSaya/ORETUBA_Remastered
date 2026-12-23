"""Controlled original OT x86 timing and exact same-slot SE23 failure proof."""

import json
from pathlib import Path
from struct import calcsize, pack, unpack
import sys

from lag_animation import digest


ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Galgame.md").is_file())
PROGRAM = ROOT / "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组"
for folder in ("工具", "逆向引擎", "原作语义"):
    sys.path.insert(0, str(PROGRAM / folder))
import ot_source_manager_state_probe as base

base.UNICORN_RUNTIME = Path(
    "X:/E盘暂存/codex借用/ISSUE-20261011-02/dispatch-20261103-thread169-ot-family208/runtime"
)
base.configure_unicorn(base.UNICORN_RUNTIME)
from lucifen_vm_micro import map_pe, SP0, STOP
from pe_min import PE
from source_ir import decode, parse_container
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ECX, UC_X86_REG_EIP, UC_X86_REG_ESP

AUDIO = ROOT / (
    "子代理工作区/ISSUE-20261011-02/unified-semantics-20261114/"
    "ot-audio-semantics/releases/audio-source-r01"
)
VECTOR = PROGRAM / "统一运行底座/catalog/semantics/S2901-v1-r03/ot-native-vector.json"
EXE_SHA = "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b"

LAG, FRAMES, GROUPS, IMAGES, TASK, DISPLAY, MANAGER, VTABLE = range(0x1180000, 0x1200000, 0x10000)
ADD_TASK = VTABLE + 0x200
INIT_TASK, UPDATE_TASK, SUBMIT, PLACE = 0x4573A0, 0x457260, 0x4466C0, 0x43A170
TASK_VTABLE, STATE_BYTE = 0x4EDE98, 0xF4


def original_exe():
    pe = PE(str(base.EXE_PATH))
    assert digest(pe.data) == EXE_SHA
    return pe


def script_probe_setup():
    sys.path.insert(0, str(AUDIO))
    import probe_audio_source as native

    handlers = {r["vec_index"]: r["handler_va"] for r in json.loads(VECTOR.read_bytes())}
    return native, handlers


class NativeClock:
    def __init__(self, pe, clip):
        self.uc = map_pe(pe)
        self.uc.mem_map(LAG, 0x80000)
        self.draws = []
        self.boundaries = []
        self.clock = None
        for addr, value in {
            LAG + 0x0C: 1, LAG + 0x14: FRAMES, LAG + 0x18: GROUPS,
            LAG + 0x1C: len(clip.images), LAG + 0x20: IMAGES,
            GROUPS: 0, TASK: TASK_VTABLE, MANAGER: VTABLE, VTABLE + 4: ADD_TASK
        }.items():
            self.uc.mem_write(addr, pack("<I", value))
        assert self.read(TASK_VTABLE + 8, "<I") == (UPDATE_TASK,)
        frame_bytes = b"".join(pack("<iIhhI", f.image_index, f.duration_ms, *f.position, f.flags) for f in clip.frames)
        tail = pack("<iIhhI", *clip.original_terminal)
        offset = 24  # Layout is pinned and independently parsed from the canonical bytes by verify.py.
        assert clip.raw[offset:offset + len(frame_bytes) + len(tail)] == frame_bytes + tail
        self.uc.mem_write(FRAMES, clip.raw[offset:offset + len(frame_bytes) + len(tail)])
        self.uc.hook_add(UC_HOOK_CODE, self.hook)

    def read(self, address, format):
        return unpack(format, self.uc.mem_read(address, calcsize(format)))

    def hook(self, uc, address, _size, _data):
        if address not in (SUBMIT, ADD_TASK, PLACE):
            return
        sp = uc.reg_read(UC_X86_REG_ESP)
        if address == SUBMIT:
            image, mode, x, y = self.read(sp + 4, "<IIii")
            assert uc.reg_read(UC_X86_REG_ECX) == TASK + 0x30 and mode == 0
            assert (image - IMAGES) % 128 == 0 and 0 <= (image - IMAGES) // 128 < 49
            self.draws.append([self.clock, (image - IMAGES) // 128, x, y])
            stack_bytes = 16
        elif address == ADD_TASK:
            assert self.read(sp + 4, "<4I") == (TASK, 0, 0, 0)
            self.boundaries.append("attach_visual_task")
            stack_bytes = 16
        else:
            assert uc.reg_read(UC_X86_REG_ECX) == DISPLAY + 0x0C
            sprite, order, flags = self.read(sp + 4, "<3I")
            assert sprite == TASK + 0x30
            self.boundaries.append(["attach_sprite_to_visual_owner", order, flags])
            stack_bytes = 12
        uc.reg_write(UC_X86_REG_EAX, 0)
        uc.reg_write(UC_X86_REG_EIP, self.read(sp, "<I")[0])
        uc.reg_write(UC_X86_REG_ESP, sp + 4 + stack_bytes)

    def call(self, target, *args):
        self.uc.mem_write(SP0, pack(f"<{len(args) + 1}I", STOP, *args))
        self.uc.reg_write(UC_X86_REG_ECX, TASK)
        self.uc.reg_write(UC_X86_REG_ESP, SP0)
        self.uc.emu_start(target, STOP, timeout=1000000, count=20000)
        assert self.uc.reg_read(UC_X86_REG_EIP) == STOP
        return self.uc.reg_read(UC_X86_REG_EAX)

    def create(self, resource=LAG):
        return self.call(INIT_TASK, MANAGER, DISPLAY, resource, 0, 0, 0, 1, 1, 0)

    def advance(self, tick):
        self.clock = tick
        old = len(self.draws)
        done = self.call(UPDATE_TASK, tick)
        return {"time": tick, "issued": self.draws[old:],
                "state": self.read(TASK + STATE_BYTE, "<B")[0], "return": done}


def ot_clock(clip):
    pe = original_exe()
    failed = NativeClock(pe, clip)
    assert failed.create(0) == 1 and not failed.draws and not failed.boundaries
    clock = NativeClock(pe, clip)
    assert clock.create() == 0
    start = clock.draws[0]
    assert clock.read(TASK + STATE_BYTE, "<4B") == (0, 1, 1, 0)
    assert clock.boundaries == ["attach_visual_task", ["attach_sprite_to_visual_owner", 0, 0]], clock.boundaries
    probes = sorted({*clip.starts, *(x - 1 for x in clip.starts[1:]), clip.duration_ms, clip.duration_ms + 1})
    dense = [clock.advance(t) for t in probes]
    assert dense[-2] == {"time": 4980, "issued": [], "state": 2, "return": 0}
    assert dense[-1] == {"time": 4981, "issued": [], "state": 2, "return": 1}
    expected = [[f.start_ms, f.image_index, *f.position] for f in clip.frames]
    expected[0][0] = None
    assert clock.draws == expected, clock.draws[-5:]
    clock = NativeClock(pe, clip)
    assert clock.create() == 0
    sparse = [clock.advance(t) for t in (100, 132, 133, 1100, 2100, 6500, 6600)]
    assert [r["return"] for r in sparse] == [0, 0, 0, 0, 0, 0, 1]
    assert sparse[-2]["issued"] == [[6500, 48, 288, 240]]
    return {"exe_sha256": EXE_SHA, "source_constructor": "0x4573a0", "source_vtable": "0x4ede98",
            "source_tick": "0x457260", "initial_submission": start, "dense_samples": dense,
            "sparse_samples": sparse, "native_task_attachment": clock.boundaries,
            "null_input_initialization_return": 1,
            "scope": "Original x86 initializer and tick with real parsed rows. Sprite, placement, and manager attachment captured at controlled ports."}


def ot_entry():
    source_root = ROOT / "工程/我们没有翅膀/解包/SCRIPT"
    path = source_root / "logo.sob"
    raw = path.read_bytes()
    assert digest(raw) == "48b3e2eaf69a58301e8ff82f1c9892d483a92fc75dbe752b57d03318b49ba6eb"
    by_pc = {r["codeoffset"]: r for r in decode(parse_container(raw, path.name))}
    anchored = {}
    for pc, native in {
        648: 504, 788: 508, 900: 414, 944: 537, 992: 538, 1084: 207, 1152: 578, 1180: 551,
        1256: 208, 1456: 207, 1524: 578, 1552: 551, 1628: 208, 1936: 505
    }.items():
        r = by_pc[pc]
        assert r["op"] == 5 and r["operands"][0]["relocations"][0]["value"] == native
        anchored[str(pc)] = native
    assert by_pc[1016]["raw_operands"][1] == 1500
    assert by_pc[16]["raw_operands"][0] == 0 and by_pc[1892]["raw_operands"][0] == 1
    native, handlers = script_probe_setup()
    pe = original_exe()

    class LogoVM(native.SourceGuest):
        def __init__(self, inputs):
            self.inputs = inputs
            self.calls_seen = []
            super().__init__(pe, handlers, modules=("logo.sob", "func_lib.sob"))

        def hook(self, uc, address, size, data):
            n = self.reverse.get(address)
            if n in self.inputs:
                pc = self.trace[-1]["offset"]
                count = {504: 2, 508: 5, 414: 3, 537: 1}.get(n, 0)
                frame = native.rd(uc, uc.reg_read(native.ESP) + 4)
                args = [native.rd(uc, frame + 4*i) for i in range(count)]
                if n == 504:
                    args[0] = self.string_bytes(args[0])[:-1].decode("ascii")
                value = self.inputs[n]
                self.calls_seen.append({"pc": pc, "native": n, "args": args, "controlled_return": value})
                return self.return_(value)
            return super().hook(uc, address, size, data)

    entry = []
    for ok in (True, False):
        display, loaded, effect = native.M+0xF100, native.M+0xF300, native.M+0xF400
        vm = LogoVM({504: loaded if ok else 0, 508: effect if ok else 0, 414: 0, 537: 0})
        vm.run("logo.sob", 620, 968, {896: display})
        assert [x["pc"] for x in vm.calls_seen] == [648, 788, 900, 944]
        assert vm.calls_seen[0]["args"] == ["sys\\logo.lag", 0]
        assert vm.calls_seen[1]["args"] == [display, loaded if ok else 0, 0, 0, 0xFFFFFFFF]
        assert vm.calls_seen[2]["args"] == [display, 0xFFFFFF, 1]
        entry.append({"resource_present": ok, "calls": vm.calls_seen})
    phases = []
    for name, begin, end, ports, called, g910 in (
        ("1500_still_early", 972, 1084, {538: 1500}, [992], 0),
        ("1501_enters_late", 972, 1420, {538: 1501}, [992], 0),
        ("early_empty_or_finished", 1052, 1904, {207: 0, 578: 1, 551: 1}, [1084], 0),
        ("early_mouse_busy_cancel", 1052, 1280, {207: 1, 578: 1, 551: 0, 208: 1}, [1084, 1152, 1180, 1256], 0),
        ("late_natural_end_no_optional_sound", 1424, 1904, {207: 0, 578: 1, 551: 1}, [1456], 1),
        ("late_confirm_busy_cancel", 1424, 1652, {207: 1, 578: 0, 551: 1, 208: 1}, [1456, 1524, 1552, 1628], 0),
    ):
        vm = LogoVM(ports)
        vm.run("logo.sob", begin, end, {910: 0})
        flag = native.rd(vm.uc, native.VAR + 16*910)
        assert [x["pc"] for x in vm.calls_seen] == called and flag == g910, (name, vm.calls_seen, flag)
        phases.append({"case": name, "begin": begin, "stop": end, "calls": vm.calls_seen, "g910_after": flag})
    return {"script_sha256": digest(raw), "script_native_calls_at_sob_code": anchored,
            "script_threshold_at_1016_ms": 1500, "g910_writes": [[16, 0], [1892, 1]],
            "script_load_and_create": entry, "script_wait_sample_cases": phases,
            "scope": "Original SOB code and bounded VM slices. Resource and device port responses are controlled; no original window."}


def se23():
    native, handlers = script_probe_setup()
    scene = "s04_13b.sob"
    guest = native.SourceGuest(original_exe(), handlers, modules=("s01_02a.sob", scene, "func_lib.sob"))
    expected_scene_sha = "91749ccc2325febdae9bef1af8b4e2be43eb4f69830a4c31354e513a38217061"
    assert guest.modules[scene]["raw_sha256"] == expected_scene_sha
    request = guest.modules[scene]["body"][51701:51701 + 12]
    assert request == b"SE\\SE23.OGG\0"
    normal = {853: 0, 905: 0, 914: 0, 915: 0}
    old = guest.run("s01_02a.sob", 1408, 1440, normal, open_result=0)
    assert any(e["event"] == "backend-play" and e["channel"] == 8 for e in old["events"])
    miss = guest.run(scene, 3548, 3588, normal, open_result=7)
    assert [(e["event"], e["channel"]) for e in miss["events"]] == [
        ("release-boundary", 8), ("resource-open-boundary", 8)]
    assert [(s["index"], s["native_eax"]) for s in miss["native"] if s["index"] in (665, 668)] == [(665, 2), (668, 0)]
    assert miss["slots"][8]["primary_offset"] is None
    peek = native.M + 0xCF00
    native.wr(guest.uc, peek, 8)
    native.wr(guest.uc, SP0, STOP)
    native.wr(guest.uc, SP0 + 4, peek)
    guest.uc.reg_write(UC_X86_REG_ESP, SP0)
    guest.uc.emu_start(handlers[673], STOP, timeout=1000000, count=1000)
    queried_busy = guest.uc.reg_read(UC_X86_REG_EAX)
    assert queried_busy == 0
    gated = guest.run(scene, 3548, 3588, {**normal, 905: 1}, open_result=7)
    assert not gated["events"] and not any(s["index"] in (665, 668) for s in gated["native"])
    return {"source": "OT", "scene": scene, "pc": 3572, "use_id": 53462, "asset_key": "OT:SE.LPK/se23.ogg",
            "source_scene_sha256": expected_scene_sha, "archive_status": "missing_original_exact_request",
            "canonical_id": None, "original_buffered_slot": 8, "native_calls": miss["native"],
            "controlled_port_events": miss["events"], "prior_slot_8": old["slots"][8],
            "after_missing_slot_8": miss["slots"][8], "native_h673_busy_after_fail": queried_busy,
            "source_continue_sob_code": miss["stop"], "g905_nonzero_never_attempted_load": True,
            "scope": "Original scene and helper, native H665/H668/H673; resource-open result, release device boundary, key/config state and prior source sample are controlled."}

