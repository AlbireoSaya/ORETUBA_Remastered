"""Read OTA's original system instruction plane for the unified performance record."""

from collections import Counter
from pathlib import Path
import runpy
import sys


SYSTEM_MODULE_CUES = {
    ("main", 656): ("从合法重选或读取路径进入原剧情", "命名及当前位置取原快照控制。"),
    ("main", 704): ("原服务模式3返回／中止", "已证 H793 泵停止且应用位为0时由外层走此口。"),
    ("main", 1156): ("首开幕门", "G249 的原读取决定是否进入50_1；沿实际源操作及条件。"),
    ("main", 2112): ("从原鉴赏状态进入场景", "保留鉴赏状态及原 retTgsExp。"),
    ("main", 2180): ("消费鉴赏的原剧情返回字", "结果0回@1904，3交原重置，负值按外层判断。"),
    ("main", 2472): ("鉴赏成功接原姿态", "该路径先写 G267=1，正常入口另看@656。"),
    ("main", 2744): ("保存本次原入口 G255", "保留入口模式供原剧情变量重置后送回。"),
    ("main", 2756): ("按原声明恢复六项活动变量", "共享函数 @19544 内实际 H26(2,0)，恢复 G255、G256、G286–G289，G285 暂不变。"),
    ("main", 2772): ("归还本次原入口 G255", "普通新篇章和所选追加篇为0，隐藏篇1，冷开幕−1。"),
    ("main", 3020): ("按原场名与模式开启或续原剧情", "H793 使用原活动上下文，结果写具名 retTgsExp。"),
    ("main", 3088): ("消费普通剧情的原返回字", "普通结果0经 @3492，初始化守卫失败等负值另循原出口。"),
    ("eyecatch", 5384): ("读眼幕原持续推进位", "H58(9,3) 读取 +4F0/+4F1，原子脚本依结果决定省等。"),
    ("extra", 12892): ("读取隐藏篇门", "合格条件为 G24 低位为1且 G253=0，原分支读取相关准备状态。"),
    ("title", 11948): ("在原控件中心等鼠标移动", "-1 走原中止@12036；已验 0/1/-2 到@12056。"),
    ("saveload", 24752): ("异步把光标移向存取页的原控件", "结果句柄写 FRAME-20，后续原@25540轮询。"),
    ("saveload", 25540): ("轮询存取页同一个原光标句柄", "读低字节，非零回@25496等待，零走@25604然后回前台。"),
    ("gallery", 125408): ("图库调用本地画像查看辅助", "原子入口@109948，原后继@125416。"),
    ("gameinit", 1576): ("登记原 GAMEDATA 存储区", "原 H34 使用本版声明与已初始化的变量块。"),
    ("gameinit", 1612): ("加载剧情完成位与菜单记忆", "H36 读旗2的255项，缺文件回1并保留声明后的值。"),
}
FRAME_GROUPS = ("global_data_address", "native_function", "named_runtime_address",
                "shared_function_area", "module_area_address")


class SystemPositions:
    def __init__(self, base):
        self.base = base
        system = base.SEM / "ota-3230-system-calls"
        self.paths = {
            "sob_decoder": system / "audit_system.py",
            "sob_loader": base.FORMAL.parent.parent.parent / "编程组/工具/lucifen_sob_loader.py",
            "sob_index": system / "r02/system-index.json",
            "sob_review": system / "r02/manifest-original.json",
            "sob_supplement": base.SEM / "ota-3237-service-guide/r06/service-index-delta-r06.json",
            "story_return_review": base.SEM / "ota-3246-story-returns/r02/manifest.json",
            "state_lifecycle": base.SEM / "ota-3238-state-lifecycle/r01/HANDOFF.md",
            "service_h58": base.SEM / "ota-3232-story-services/h58-call-inventory-r01.json",
            "service_h58_review": base.SEM / "ota-3232-story-services/manifest-original-r02.json",
        }
        self.audit = runpy.run_path(str(self.paths["sob_decoder"]))
        self.loader = runpy.run_path(str(self.paths["sob_loader"]))
        self.ledger = base.load(self.paths["sob_index"])
        frame_index = base.load(self.paths["service_h58"])
        self.sob_h58 = {(r["module"], r["code_call"]): r for r in frame_index["sob"]}
        self.sob_open_native = {
            (r["site"].split(":")[0], int(r["site"].split(":")[1])): (
                doc["path_category"], doc["player_effect_family"], doc["effect_boundary"],
            )
            for doc in base.load(self.paths["sob_supplement"])["remaining"] for r in doc.get("calls", [])
        }
        self.tob_h58 = {}
        for r in frame_index["tob"]:
            self.tob_h58.setdefault((r["module"], r["parent_pc"]), []).append(r)

    def annotate(self, doc, raw, rules, counts):
        source = doc["original_scene"]
        name = source["script"]
        original = self.ledger["modules"][name]
        assert source["source_sha256"] == original["sha256"]
        if raw[:4] == b"SOB1":
            self.declarations(doc, raw, counts)
        else:
            self.instructions(doc, raw, rules, counts)

    def declarations(self, doc, raw, counts):
        sob = self.loader["parse_sob1"](raw)
        assert len(doc["events"]) == len(sob["records"]) == 291
        for event, row in zip(doc["events"], sob["records"]):
            assert event["parameters"] == row
            slot = row["index"]
            off = row["offset"]
            fb = row["fileoffset"]
            initial = sob["initial_data"][off:off + 4]
            event["linear_fact"] = {
                "record_sha256": self.base.digest(raw[fb:fb + 10]),
                "declaration_index": slot, "file_offset": fb,
                "initial_word": int.from_bytes(initial, "little"),
                "initial_word_relocation": sob["local_relocations"].get(off),
                "persistence_domain": {2: "original_global", 1: "original_active", 0: "original_nonpersistent_declaration"}[
                    row["flags"]
                ],
            }
            counts["sob_declarations"] += 1
        doc["system_source"] = {"magic": "SOB1", "declarations": len(sob["records"])}

    def instructions(self, doc, raw, rules, counts):
        scene = doc["scene"]
        name = doc["original_scene"]["script"]
        module = self.loader["parse_container"](raw, name)
        starts, _, rel, switches = self.audit["decode"](module)
        switch_index = {r["pc"]: r for r in switches}
        assert len(starts) == self.ledger["modules"][name]["instructions"]
        sob_events = {r["site"]["offset"]: r for r in doc["events"] if r["site"]["coordinate"] == "SOB_CODE"}
        retained = [r for r in doc["events"] if r["site"]["coordinate"] != "SOB_CODE"]
        anchors = set(sob_events) - set(starts)
        for pc, (op, end) in starts.items():
            file_pc, file_end = module["header"] + pc, module["header"] + end
            event = sob_events.get(pc)
            if event is None:
                event = {
                    "source": "OTA", "scene": scene, "site": {"coordinate": "SOB_CODE", "offset": pc, "FILE": file_pc},
                    "operation": f"ota.sob.op.{op}", "label": rules.get(str(op), {}).get("label", f"源 VM 指令 {op}"),
                    "parameters": None, "condition": None, "resources": [], "next": {},
                    "evidence": ["sob_decoder", "sob_review"], "status": "original_instruction",
                    "open_items": [], "original": None, "reader": str(op) in rules,
                }
                sob_events[pc] = event
                counts["sob_new_explicit_instruction"] += 1
            assert event["site"].get("FILE", file_pc) == file_pc
            event["site"]["FILE"] = file_pc
            previous = event["next"]
            if op in {0, 1, 2}:
                previous["normal_return"] = (
                    {"kind": "yield_after_prefetch", "continuation": end} if op == 0
                    else {"kind": "pop_original_return_word", "zero_stops": True, "sets_value_if_nonzero": op == 2}
                )
            elif op == 7:
                previous["runtime_switch"] = switch_index[pc]
            elif op not in {6, 30} and end in starts:
                assert previous.get("lexical", {}).get("offset", end) == end
                previous.setdefault("lexical", {"offset": end})
            event["linear_fact"] = {
                "opcode": op, "code_end": end,
                "record_sha256": self.base.digest(raw[file_pc:file_end]),
                "operands": [self.raw_operand(module, rel, pos) for pos in range(pc + 4, end, 4)],
                "scope": "original_source_words_and_relocations",
            }
            if str(op) in rules:
                event["rule"] = f"sob.{op}"
            if cue := SYSTEM_MODULE_CUES.get((scene, pc)):
                event["context_cue"] = {"label": cue[0], "boundary": cue[1]}
                event["reader"] = True
            if op == 5:
                self.annotate_call(event, module, counts)
            counts["sob_instructions"] += 1
        for pc in anchors:
            assert sob_events[pc]["operation"] == "ota.system.resource_anchor"
        retained.extend(sob_events.values())
        doc["events"] = sorted(retained, key=lambda r: (r["site"]["coordinate"], r["site"]["offset"]))
        doc["system_source"] = {
            "magic": module["magic"], "code_file_offset": module["header"], "code_bytes": module["ss"],
            "code_and_data_bytes": module["se"], "instructions": len(starts),
        }

    @staticmethod
    def raw_operand(module, rel, pos):
        operand = {"code_offset": pos, "word_on_disk": module["cells"][pos // 4]}
        if pos in rel:
            group, index = rel[pos]
            operand["relocation"] = {"group": group, "value": index, "domain": FRAME_GROUPS[group]}
        return operand

    def annotate_call(self, event, module, counts):
        pos = event["site"]["offset"]
        original = event["original"]
        assert original["code_pc"] == pos and original["source_sha256"] == module["hash"]
        bank = event["linear_fact"]["operands"][0]["relocation"]
        assert bank["group"] == 1 and bank["value"] == original["bank_index"]
        counts["sob_native_calls"] += 1
        if original["bank_index"] == 58:
            row = self.sob_h58[module["name"], pos]
            assert row["source_sha256"] == module["hash"] and row["physical_call_pc"] == event["site"]["FILE"]
            event["service_frame"] = row
            event["purpose_rule"] = f"h58.{row['selector']}"
            counts["sob_h58_frames"] += 1
        if pending := self.sob_open_native.get((event["scene"], pos)):
            category, family, boundary = pending
            event["remaining_service_evidence"] = {"category": category, "family": family, "boundary": boundary}
            counts["sob_explicit_pending_guide_sites"] += 1
