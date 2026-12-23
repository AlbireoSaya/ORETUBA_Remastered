from pathlib import Path
import json
import hashlib

here = Path(__file__).resolve().parent
unified = here.parents[2]
root = unified.parents[3]
borrow = Path(r"X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
fixed = borrow / "Astra-3001/restore-marker2-delta-r01/canonical"
profile = json.loads((fixed / "ot_3001_profile_marker2_r09.json").read_text("utf-8"))
profile["version"] = "OT3112-selected-slot-probe-r01"
profile["adapter"] = "probe_selected_slot.tjs"
profile["timeoutMs"] = 45000
profile["prepareHook"] = {"path": "prepare_restore3112.py", "function": "prepare"}
profile["request"] = {"mode": "interactive"}
profile["sourcePins"] = [row for row in profile["sourcePins"] if Path(row["path"]).suffix not in (".py", ".png") and
                         "ot_restore_semantics_2801_bank_r02" not in row["path"] and
                         "ot_restore_semantics_2801_body_r02" not in row["path"] and
                         "ot_restore_semantics_2801_restore_services_r01" not in row["path"] and
                         "ot_restore_services_r02" not in row["path"]]
profile["sourcePins"] += [
    "../adapter.tjs",
    "../runtime/ot_call_controller_r02.tjs", "../runtime/ot_module_loader_2803_r01.tjs",
    "../runtime/ot_module_catalog_2803_r01.tjs", "../runtime/ot_app_extra_context_2803_r01.tjs",
    "../runtime/ot_config_getter_r02.tjs", "../runtime/ot_config_getter_data_r02.tjs",
    "../runtime/ot_source_image_2803.tjs", "../runtime/ot_voice_buffer_transport_2803_r02.tjs",
]
profile["resourceRoots"]["ot.restore3112"] = "."
profile["resourceRoots"]["ot.history-code"] = r"X:/E盘暂存/codex借用/ISSUE-20261011-02/executor2912-dialogue-resume-20261114/history-cursor-r01"
profile["resourceRoots"]["ot.sys-assets"] = str(unified.parent.parent / "资源组/krkr素材库/ot/sys")
profile["request"]["mode"] = "interactive"
profile["unsupported"] = ["OT01 envelope, physical menu, nonempty optional history, full GameReset, other routes; study profile"]
profile["inputCapabilities"] = ["common UHRestore selection and input API, synthetic harness events explicitly marked"]
path = here / "profile_probe.json"
path.write_text(json.dumps(profile,ensure_ascii=False,indent=2)+"\n","utf-8")
