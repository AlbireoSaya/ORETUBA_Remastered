"""核 01D 原选择服务对九张原状态图的依赖和使用阶段。"""

from contextlib import closing
import json
from pathlib import Path
import struct
import sys

from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from 构建 import BASE, RESEARCH, RESOURCES, ROOT, SOURCE_TOB, connect, file_sha, rows, sha

PE_TOOLS = RESOURCES.parent / "编程组/逆向引擎"
sys.path.insert(0, str(PE_TOOLS))
from pe_min import PE

EXE = ROOT / "备份/我们没有翅膀R-安装介质/SET_UP/ORETUBAR.EXE"
CHOICE = RESEARCH / "choice-layout/origin-accept-r02"
ADJUDICATION = RESEARCH / "review/choice-origin-accept-r02/review.md"
SPLICE = RESOURCES / "剧本/Godot正式剧本/原作演出/OTV和OTR和NP/跨源原位指令.jsonl"
SCENE = "s03c_01d.tob"


def original_widget():
    pe = PE(str(EXE))
    asm = Cs(CS_ARCH_X86, CS_MODE_32)

    def read(address, size):
        return pe.read_rva(address - pe.image_base, size)

    def section(start, end):
        raw = read(start, end - start)
        return list(asm.disasm(raw, start)), sha(raw)

    vtable = {off: struct.unpack("<I", read(0x51B378 + off, 4))[0] for off in (0x80, 0x84, 0x90, 0xAC)}
    assert vtable == {0x80: 0x4B5440, 0x84: 0x4B5C70, 0x90: 0x4B6990, 0xAC: 0x4EB160}
    setup, setup_sha = section(0x431066, 0x4310A3)
    names = {}
    for op in setup:
        if op.mnemonic == "push":
            ptr = int(op.op_str, 0)
            if ptr >= pe.image_base:
                name = read(ptr, 16).split(b"\0", 1)[0].decode("ascii")
                assert name.startswith("SYS/SEL")
                names[name.lower().removeprefix("sys/")] = op.address
    assert len(names) == 9
    assert [(i.address, i.op_str) for i in setup if i.mnemonic == "call"] == [(0x43109D, "dword ptr [edx + 0x90]")]
    assert [(i.mnemonic, i.op_str) for i in setup[-5:]] == [
        ("push", "0"), ("push", "0"), ("push", "1"), ("mov", "ecx, esi"), ("call", "dword ptr [edx + 0x90]")]
    record, record_sha = section(0x43FC2D, 0x43FCDB)
    assert {op.op_str for op in record if op.mnemonic == "call"} == {
        "dword ptr [edx + 0x80]", "dword ptr [edx + 0xac]", "dword ptr [edx + 0x84]"}
    wait, wait_sha = section(0x43FB80, 0x43FBCA)
    assert [(i.address, i.op_str) for i in wait if i.mnemonic == "call"] == [
        (0x43FBAF, "0x436d50"), (0x43FBC1, "0x431970")]
    assert any(i.address == 0x43FB95 and i.op_str == "eax, 0x6550" for i in wait)
    assert any(i.address == 0x43FB9C and i.op_str == "eax, dword ptr [esi + 0x5fbc]" for i in wait)
    return names, {"original_exe_sha256": sha(pe.data), "choice_layout_vtable": "0x51B378",
                   "setup_span_sha256": setup_sha, "op13_widget_registration_span_sha256": record_sha,
                   "op17_handler_span_sha256": wait_sha}


def choice_dependencies(r02, held):
    setup_names, machine = original_widget()
    path = json.loads((CHOICE / "source-path.json").read_bytes())
    widget = json.loads((CHOICE / "widget-input-receipt.json").read_bytes())
    assert machine["original_exe_sha256"] == path["exe_sha256"]
    source = (SOURCE_TOB / SCENE).read_bytes()
    assert sha(source) == path["script_sha256"]
    orig = json.loads((BASE / "场景" / f"{SCENE}.json").read_bytes())
    graph = next(r for r in rows(SPLICE) if r["step"]["id"] == "handoff-otr-01d-at-12480")
    step = graph["step"]
    assert step["args"]["target"] == {"source": "OTR", "scene": SCENE, "original_byte_offset": 14494}
    assert step["args"]["original_prompt_literal"]["sha256"] == sha(source[14494:14504])
    assert step["when"]["prior_wait_result"] == "normal_success"
    assert step["when"]["same_visit_state"] and step["when"]["require_r_choice_history_owner"]
    steps = {r["before"]: r for r in path["steps"]}
    assert steps[14534]["fields"]["rows"] == 2 and steps[14534]["fields"]["queue"] == 0
    assert steps[14584]["G716"] == 0 and steps[14584]["G715"] == [576, 577]
    assert steps[14959]["next"] == 15191 and steps[15191]["next"] == 15209
    assert set(widget["accepted"]) == {"0", "1"}
    templates = widget["stock_templates"]
    assert set(templates) == set(setup_names)
    for picked in widget["accepted"].values():
        assert len(picked["loaded"]) == len(set(picked["loaded"])) == 9
        assert set(picked["loaded"]) == set(setup_names)
        assert picked["wait_pump"]["row_count"] == 2 and picked["wait_pump"]["flag"] == 1
        assert "0x4b6990" in picked["call_order"]
    assert widget["stopped_pump"]["state"]["inner_result"] == "0xffffffff"

    dependencies = []
    db_file = ROOT / "工具/五源素材索引/asset-index.sqlite3"
    with closing(connect(db_file)) as db:
        for u in rows(r02 / "准入差额.jsonl"):
            use_id, key = u["use_id"], u["asset_key"]
            assert u["scene"] == SCENE and u["admit_assets"] is False
            db_site, native_key, raw = db.execute(
                "SELECT site_json,asset_key,record_json FROM asset_use WHERE use_id=? AND source='OTR'", (use_id,)
            ).fetchone()
            binding = json.loads(raw)
            assert json.loads(db_site) == u["site"] and native_key == key
            assert binding["use_id"] == u["original_use_fingerprint"]
            name = Path(binding["name"]).name.lower()
            pointer = int(binding["via"]["site"].rsplit("@", 1)[1])
            pc = binding["offset"]
            call = next(c for c in orig["calls"] if c["coordinate"]["start"] == pc)
            coord = call["coordinate"]
            assert coord["sha256"] == u["record_sha256"] == sha(source[pc:coord["end"]])
            assert (pc, call["operation"]["native"]) in [(14534, "op13"), (15209, "op17")]
            assert pointer == setup_names[name]
            dependencies.append({
                "source": "OTR", "scene": SCENE, "site": u["site"], "use_id": use_id, "asset_key": key,
                "asset_original_header": templates[name], "PE_setup_name_push": hex(pointer),
                "usage": "register_rows_on_initialized_widget" if pc == 14534 else "reuse_rows_in_widget_wait",
                "scope_allows_control": True, "admit_assets": False, "library": held[use_id],
            })
    assert len(dependencies) == 18
    assert len({u["asset_key"] for u in dependencies}) == 9
    return {
        "source": "OTR", "scene": SCENE, "scope": "original_choice_control_service_evidence",
        "machine_evidence": machine,
        "reused_evidence_sha256": {p.as_posix(): file_sha(p) for p in (
            ADJUDICATION, CHOICE / "source-path.json", CHOICE / "widget-input-receipt.json", SPLICE)},
        "precondition": {
            "original": "ordinary choice widget configured with mode 1 and the nine stock resources",
            "setup_name_load": "0x43109D -> widget vtable+0x90 -> 0x4B6990",
            "original_nonempty_prompt_start": 14494, "setup_variant": [1, 0, 0],
            "scope_boundary": step["when"],
        },
        "dispatch": [
            {"position": 14534, "opcode": 13, "after_prompt_completion": True,
             "function": "0x43FBD0", "registered_rows": 2, "reuses_preconfigured_widget": True},
            {"position": 15209, "opcode": 17, "function": "0x43FB80",
             "ordinary_if": {"ctx+4F9": 0, "ctx+7550": "ctx+6550", "ctx+5FBC": "nonzero"},
             "active_then_wait": "0x436D50", "outside_ordinary_conditions": "no ordinary widget-wait admission",
             "successful_selection": {"device_events": [20, 21], "write_G752": [0, 1]},
             "stop_pump": "no accepted row", "reuses_preconfigured_widget": True},
        ],
        "dependencies": dependencies,
        "scope_conclusion": "same_nine_assets_associated_with_two_positions",
        "unverified": ["original_window_raster_for_each_A_B_G_state", "combined_OT_to_R_to_OT_load_and_visual",
                       "alternate_mode_4F9_nonzero_visual_behavior"],
    }
