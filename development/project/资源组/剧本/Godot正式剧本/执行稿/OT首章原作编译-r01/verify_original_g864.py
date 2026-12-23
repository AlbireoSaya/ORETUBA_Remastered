"""Bounded original VM checks for the chapter's G864 gate. No game process."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys


EVIDENCE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
STARTUP = EVIDENCE / "sol-3124-ot-startup"
PROBE = EVIDENCE / "sol-3148-ot-multistage-scene-change"
MODULES = ("main", "advinit", "s00_00", "op", "movieplay", "s01_01a", "func_lib")


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def raw_references(root, source_ir):
    archives = root / "工程/我们没有翅膀/解包/SCRIPT"
    result = {}
    for stem in MODULES:
        path = archives / f"{stem}.sob"
        module = source_ir.parse_container(path.read_bytes(), path.name)
        uses = []
        for instruction in source_ir.decode(module):
            for operand_index, operand in enumerate(instruction["operands"]):
                for reloc in operand["relocations"]:
                    if (reloc["table"], reloc["value"]) == (0, 864):
                        uses.append({"pc": instruction["codeoffset"], "opcode": instruction["op"],
                                     "operand_index": operand_index, "operands": instruction["raw_operands"]})
        result[path.name] = {"sha256": module["hash"], "direct_relocations": uses}
    return result


def producer_scan(root, source_ir):
    source = root / "工程/我们没有翅膀/解包/SCRIPT"
    counts = Counter()
    nonzero_writes = []
    for path in sorted(source.glob("*.sob")):
        raw = path.read_bytes()
        counts[raw[:4].decode("ascii")] += 1
        if raw[:4] not in (b"SOB0", b"SOB2"):
            continue
        module = source_ir.parse_container(raw, path.name)
        if 864 not in module["maps"][0].values():
            continue
        for item in source_ir.decode(module):
            for ix, operand in enumerate(item["operands"]):
                if not any(r["table"] == 0 and r["value"] == 864 for r in operand["relocations"]):
                    continue
                if (item["op"], ix) == (32, 0):
                    counts["direct_reads"] += 1
                else:
                    assert (item["op"], ix) == (31, 1)
                    counts["direct_writes"] += 1
                    value = item["raw_operands"][0]
                    if value:
                        nonzero_writes.append({"module": path.name, "sha256": module["hash"],
                                               "pc": item["codeoffset"], "value": value})
    assert [(r["module"], r["pc"], r["value"]) for r in nonzero_writes] == [
        ("scskip.sob", 21128, 1), ("ssskip.sob", 20904, 1)]
    return {"counts": counts, "static_nonzero_direct_writes": nonzero_writes}


def verify_h1_preservation(startup):
    class HandoffSample(startup.Sample):
        focus = {("s00_00", 932), ("s00_00", 956), ("s01_01a", 6144), ("s01_01a", 6168)}

        def visit(self, machine, address, size, context):
            if address == 0x433675:
                site = self.locate(self.read(startup.CTX + 8))
                if site in self.focus:
                    self.event("handoff_state", site=site, G864=self.read(self.global_ptr(864)))
            super().visit(machine, address, size, context)

    executable = startup.GAME / "ORE_TUBA.EXE"
    registered = startup.registration(executable)
    assert registered["exe_sha256"] == startup.existing.EXPECTED_EXE_SHA256
    startup.existing.configure_unicorn(startup.RUNTIME)
    if "s01_02a" not in startup.MODULE_NAMES:
        startup.MODULE_NAMES.append("s01_02a")
    modules = {name: startup.read_module(name) for name in startup.MODULE_NAMES}
    vector = [row["handler_va"] for row in registered["vector"]]
    declaration = startup.parse_sob1((startup.SOURCE / "user_var.sob").read_bytes())
    rows = []
    for source, pc, destination in (("s00_00", 796, "s01_01a"), ("s01_01a", 6008, "s01_02a")):
        for value in (0, 2):
            vm = HandoffSample(startup.PE(str(executable)), modules, vector, declaration)
            vm.write(vm.global_ptr(864), value)
            result = vm.run(source, pc, (destination, 0))
            assert result["stop"] == {"kind": "source_site", "site": (destination, 0)}
            assert result["globals"]["864"] == value
            native_sites = [e for e in result["events"] if e["kind"] == "handoff_state"]
            assert len(native_sites) == 2 and all(e["G864"] == value for e in native_sites)
            rows.append({"entry": result["entry"], "at_H1_and_RET": native_sites,
                         "destination": result["stop"]["site"], "load": startup.loads(result),
                         "G864_in": value, "G864_out": result["globals"]["864"]})
    return rows


def run_cases(guest_type, vm):
    cases = []
    for g864, g905 in ((0, 0), (1, 0), (2, 0), (0xFFFFFFFF, 0), (2, 1)):
        guest = guest_type("s01_01a.sob", g905=g905)
        declared_default = guest.global_read(864)
        assert declared_default == 0
        guest.global_write(864, g864)
        guest.w(vm.CTX + 8, vm.CALLER + 504)
        guest.w(vm.CTX + 12, vm.STACK)
        guest.w(vm.CTX + 16, 0x31415926)
        at_first_wait_or_exit = guest.step(612)
        first_resume_pc = at_first_wait_or_exit["source_pc"]
        expected_cross = g864 != 0 and g905 == 0
        if expected_cross:
            assert first_resume_pc == ["func_lib.sob", 105932]
            for elapsed_ms in (0, 400, 800):
                guest.time = 1000 + elapsed_ms
                guest.render()
                final = guest.step(612)
        else:
            final = at_first_wait_or_exit
        assert final["terminal"] == 612 and final["sp_delta"] == 0
        assert guest.global_read(864) == 0
        helpers = [row["sob_pc"] for row in guest.events if row.get("sob_pc") in (106396, 105816)]
        launches = [row["words"][1:5] for row in guest.events if row.get("native") == 251]
        assert helpers == ([106396, 105816] if g864 else [])
        assert launches == ([["cross", 1, 1, 800]] if expected_cross else [])
        cases.append({"declared_default": declared_default, "G864_in": g864, "G905_in": g905,
                      "called_helpers": helpers, "registered_crosses": launches,
                      "first_resume": first_resume_pc, "parent_exit_pc": final["terminal"],
                      "G864_out": guest.global_read(864)})
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = next(parent for parent in Path(__file__).resolve().parents
                if (parent / "Galgame.md").is_file())
    source_ir_dir = Path(__file__).resolve().parents[5] / "编程组/原作语义"
    sys.path[:0] = [str(PROBE), str(STARTUP), str(source_ir_dir)]
    import probe_scene
    import probe_original_startup
    import source_ir

    startup_samples = {}
    for name, branch in {
        "source-advinit-native-prefix-r01.json": ("bounded_run",),
        "source-s00-animated-entry-r01.json": ("result",),
        "source-late-chain-r01.json": ("result",),
        "source-movie-r01.json": ("cases", "enabled"),
    }.items():
        path = STARTUP / name
        value = json.loads(path.read_bytes())
        for key in branch:
            value = value[key]
        assert value["globals"]["864"] == 0
        startup_samples[name] = {"sha256": sha256(path), "selection": branch, "globals": value["globals"]}

    result = {
        "scope": "Original direct references, bounded startup receipts, both H1 handoffs, and x86 SOB_CODE 504→612 with render/time fixture.",
        "declaration_sha256": sha256(probe_scene.SCRIPT / "user_var.sob"),
        "probe_sha256": sha256(PROBE / "probe_scene.py"),
        "handoff_probe_sha256": sha256(STARTUP / "probe_original_startup.py"),
        "direct_references": raw_references(root, source_ir),
        "original_sob_producers": producer_scan(root, source_ir),
        "startup_samples": startup_samples,
        "h1_ret_preservation": verify_h1_preservation(probe_original_startup),
        "cases": run_cases(probe_scene.Guest, probe_scene),
    }
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()
