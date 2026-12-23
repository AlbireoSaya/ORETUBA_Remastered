"""复跑 18 个原 H698 的本地 VM 受理边界，复用 OT3157 原 x86 客体。"""

from pathlib import Path
import json
import sys


EVIDENCE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
ORIGINAL_EXE_SHA = "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b"
EMPTY = 0xFFFFFFFF
MARKER_ACTION = 20


def build(sites):
    sys.path.insert(0, str(EVIDENCE / "sol-3157-ot-choice-eligibility"))
    import probe_original_choice as known

    class PumpGuest(known.ChoiceGuest):
        def __init__(self, *args):
            super().__init__(*args)
            self.controlled_dispatch = None
            self.clock_import = None
            self.write(0x4ED468, known.INPUT + 0x30)

        def visit(self, machine, address, size, context):
            if address == known.INPUT + 0x30:
                return_pc = self.read(machine.reg_read(self.native_sp))
                self.clock_import = {0x4209AF: 0x4ED468, 0x4209C1: 0x4ED234}[return_pc]
            if address == 0x449850 and self.controlled_dispatch is not None:
                self.native_return(self.controlled_dispatch, 4)
                return
            super().visit(machine, address, size, context)

    exe = known.GAME / "ORE_TUBA.EXE"
    identity = known.registration(exe)
    assert identity["exe_sha256"] == ORIGINAL_EXE_SHA
    vec = [i["handler_va"] for i in identity["vector"]]
    assert (vec[698], vec[699]) == (0x4209A0, 0x4209D0)
    assert vec == [i["handler_va"] for i in json.loads(known.NATIVE_VECTOR.read_bytes())]
    known.existing.configure_unicorn(known.RUNTIME)
    known.boot.MODULE_NAMES = tuple(sorted({r["scene"].removesuffix(".sob") for r in sites}))
    modules = {name: known.read_module(name) for name in known.boot.MODULE_NAMES}
    declaration = known.parse_sob1((known.SOURCE / "user_var.sob").read_bytes())
    guest = PumpGuest(known.PE(str(exe)), modules, vec, declaration)
    receipts = []
    for src in sites:
        name = src["scene"].removesuffix(".sob")
        assert modules[name]["hash"] == src["source_sha256"]
        outcomes = []
        for label, controlled, clock_flag, returned in (
            ("original_inactive_manager", None, 0, -1),
            ("non_positive_branch_at_dispatch_boundary", 0, 1, 0),
            ("positive_branch_at_dispatch_boundary", 1, 0, 1),
        ):
            guest.uc.mem_write(0x503869, bytes([clock_flag]))
            guest.uc.mem_write(known.MANAGER + 0x15, b"\0")
            guest.write(known.MAILBOX, MARKER_ACTION)
            guest.controlled_dispatch = controlled
            guest.clock_import = None
            positive = returned > 0
            finish = src["h699_pc"] + 16 if positive else src["nonpositive_resume_pc"]
            actual = guest.source_run(name, src["pc"], (name, finish))
            expected_clock = 0x4ED468 if clock_flag else 0x4ED234
            assert guest.clock_import == expected_clock
            ret = guest.read(guest.bases[name] + src["native_result_word_pc"])
            mailbox = guest.read(known.MAILBOX)
            assert ret == returned & EMPTY and mailbox == (EMPTY if positive else MARKER_ACTION)
            calls = [event for event in actual["events"] if event["kind"] in ("H698", "H699")]
            assert [event["kind"] for event in calls] == (["H698", "H699"] if positive else ["H698"])
            read = None
            if positive:
                read = guest.read(guest.bases[name] + src["h699_result_word_pc"])
                assert calls[1]["site"] == (name, src["h699_pc"])
                assert calls[1]["mailbox"] == read == MARKER_ACTION
            outcomes.append({
                "case": label, "controlled_0x449850_return": controlled,
                "clock_import": hex(expected_clock), "H698_signed_return": returned,
                "reached_source_pc": finish, "H699_read_action": read,
                "mailbox_after": -1 if mailbox == EMPTY else mailbox,
            })
        receipts.append({"scene": src["scene"], "pc": src["pc"], "outcomes": outcomes})
    return {
        "exe_sha256": ORIGINAL_EXE_SHA,
        "scope": "The inactive-manager path runs the original dispatcher. Zero and positive samples control the dispatch return only. "
                 "All source branches and H699 are original. Flag and time samples are controlled. "
                 "A marker action is preloaded and no real widget action consumes it past H699.",
        "records": receipts,
    }
