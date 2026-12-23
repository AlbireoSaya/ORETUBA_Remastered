"""逐位核对 OT 十八个 H698，生成原输入分派机稿和中文说明。"""

from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import runpy


HERE = Path(__file__).resolve().parent
OT = HERE.parent
EVIDENCE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
SOURCE_LIST = OT / "共用转场-r01/系统原位待核.jsonl"
CENSUS = EVIDENCE / "sol-3113-ot-coverage/r02/report.json"
CHOICE = EVIDENCE / "sol-3157-ot-choice-eligibility/original-choice-r01.json"
HISTORY = EVIDENCE / "sol-3203-ot-original-history-replay/original-history-replay-r01.json"
SKIP = EVIDENCE / "sol-3196-ot-original-scene-skip/original-control-r02.json"
START = EVIDENCE / "sol-3124-ot-startup/ORIGINAL-STARTUP-BEHAVIOR-r01.md"
PINS = {
    SOURCE_LIST: "a73a9426f7c98b39dfc195960088c43cb73e3389b525f72dd15a2524dbc56562",
    CENSUS: "538015365c52b3660680de0e7c81a55591b4c5d1b922742a655687df3d9ba843",
    CHOICE: "b4af41977d29cb742c35d2ee8d78c9a4c3929dff47df0f5ad9938bdb2b59cab4",
    HISTORY: "c1ec13bb3efb28d64ffa9b9b00ee71961115207b0b6a4ab7ddcdef8cc4db0dc5",
    SKIP: "3f9f1a1e10d0b225007136257bca9c9748bb53fb14b65f681f7e3cd99355946c",
    START: "17a8828ee2a7c6929ed1d1354162d4bdb2c1c7f6b7fedd73b34eade249a7906f",
    EVIDENCE / "sol-3157-ot-choice-eligibility/probe_original_choice.py":
        "7441cd2eb456c23f667acc37ad27326d3c9e8fab3f127867e03dddbea3ac1663",
}


ROLES = {
    ("bgmmode.sob", 13420): ("音乐鉴赏入口", "首个动作区间为 0 至 5。具体按钮和播放纵览待以本页原控件补证。"),
    ("config1.sob", 23688): ("配置第一页", "先排除负值，再按四字节索引选择原记录。键位、滑块与逐项画面反应待核。"),
    ("config2.sob", 20636): ("配置第二页", "先排除负值，再按四字节索引选择原记录。各项开关、预听与退出待核。"),
    ("func_lib.sob", 21344): ("正文服务的较早输入循环", "H699 负值与后续公共输入助手分开。此处不能按普通选项的 20 加行号解读。"),
    ("func_lib.sob", 24292): ("正文服务的后段输入循环", "H699 之后非负动作交 +3340。实际手动翻句、自动和跳读仍由原正文任务跟随各自的状态。"),
    ("func_lib.sob", 27716): ("普通剧情选择", "按下捕获，受理松开先写行读位，再交 20 加行号。原 +27912 再写行读位，+27936 写 G913。"),
    ("func_lib.sob", 150568): ("共享服务输入循环一", "非负动作与 H698 未受理侧的 +150720 H579、+150748 H552 分开，接收者详情待核。"),
    ("func_lib.sob", 157016): ("共享服务输入循环二", "动作 0 的界面声和 G844 检查在后段原分支，具体功能键、界面时序待核。"),
    ("gallery.sob", 275164): ("画廊入口", "首个动作区间为 0 至 8。控件动作与预览的实际对应仍待核。"),
    ("history.sob", 17432): ("履历入口", "已受理动作 0 关闭，原证中的动作 1 回听第一条记录。关闭后回到原正文等待，回听是否停止另由设置决定。"),
    ("saveload.sob", 25488): ("存读档操作循环一", "0 至 11 的首个动作区间保留到各自后继，按钮和真实磁盘动作待用隔离档逐项核对。"),
    ("saveload.sob", 31896): ("存读档操作循环二", "首个动作检验为等于 0。实际写盘仍须结合当前页面与原档态逐项核对。"),
    ("saveload.sob", 34876): ("存读档操作循环三", "0 至 11 的首个动作区间保留到各自后继，和同模块不同循环分开。"),
    ("saveload.sob", 39168): ("存读档操作循环四", "0 至 11 的首个动作区间保留到各自后继，和同模块不同循环分开。"),
    ("scskip.sob", 18824): ("跳过场景提示", "已受理动作 0 确认跳过，1 取消。取消与跳过对 G912[0] 的作用分别进入原父续行。"),
    ("ssskip.sob", 18192): ("跳过后独立选项", "本场原码从 7 起，+18356 减 7，+18384 写 G913。独立控件鼠标命中与灰显还待原证。"),
    ("title.sob", 20424): ("普通标题页", "原标题已受理动作 0 的新开始分支经 @20612 到 @25564。标题进入条件与绘制、按键命中各有原证边界。"),
    ("title2.sob", 17404): ("通关标题页", "已受理动作 0 经 @17592 到 @19956。第二标题的同一输入服务不覆盖其实际素材与控件。"),
}


def digest(content):
    return sha256(content).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked(path, expected):
    data = path.read_bytes()
    require(digest(data) == expected, f"Frozen input differs: {path}")
    return data


def right_expression(instructions, pc):
    op = instructions[pc]
    right = op["operands"][1]
    require(not right["relocations"] and right["raw"] in (0, 5, 7, 8, 11, 20), f"Unexpected input comparator literal: {pc}")
    compare = {42: "lte", 44: "gte", 45: "equal"}[op["op"]]
    return {"pc": pc, "signed_action_compare": compare, "constant": right["raw"]}


def first_action_branch(module, instructions, mailbox_pc):
    post = mailbox_pc + 16
    first = post + 24 if instructions[post]["op"] == 34 else post
    tests = [right_expression(instructions, first)]
    branch = first + 16
    if instructions[branch]["op"] == 35:
        second = branch + 12
        tests.append(right_expression(instructions, second))
        require(instructions[second + 16]["op"] == 19, f"Original range mask differs: {second}")
        branch = second + 32
    require(instructions[branch]["op"] == 30, f"Original action test missing JZ: {branch}")
    return {"tests_all_true": tests, "branch_pc": branch, "match_pc": instructions[branch]["end_codeoffset"],
            "miss_pc": module["maps"][4][branch + 8]}


def read_site(raw, module, decoder):
    pc, scene = raw["pc"], raw["scene"]
    maps = module["maps"]
    ops = {r["codeoffset"]: r for r in decoder(module)}
    steps = {pc: 5, pc + 16: 43, pc + 32: 30, pc + 44: 40, pc + 56: 5}
    require(all(ops[at]["op"] == kind for at, kind in steps.items()), f"Original dispatch shape differs: {scene}+{pc}")
    require(maps[1][pc + 4] == 698 and maps[1][pc + 60] == 699
            and maps[4][pc + 12] == pc + 20 and maps[4][pc + 68] == pc + 76
            and ops[pc + 16]["raw_operands"][1] == 0,
            f"Original H698/H699 native or signed threshold differs: {scene}+{pc}")
    lead = [at for at, op in ops.items() if pc - 80 <= at < pc and op["op"] == 0]
    require(len(lead) in (1, 2), f"No original yield before dispatch: {scene}+{pc}")
    negative = maps[4][pc + 40]
    require(negative in ops and ops[negative]["decode_status"] == "decoded", f"Invalid no-action branch: {scene}+{pc}")
    labels = ROLES[(scene, pc)]
    branch = first_action_branch(module, ops, pc + 56)
    next_ops = []
    for at in (branch["match_pc"], branch["miss_pc"]):
        next_ops.append({"start_pc": at, "first_source_steps": [
            {"pc": pos, "op": op["op"], "targets": [x["value"] for arg in op["operands"] for x in arg["relocations"]]}
            for pos, op in ops.items() if at <= pos <= at + 96
        ]})
    return {
        "scene": scene, "source_sha256": module["hash"], "pc": pc, "receiver_zh": labels[0],
        "player_behavior_zh": labels[1], "closest_prior_yield_by_address": max(lead), "native_argument_count": 0,
        "native_result_word_pc": pc + 20, "test_pc": pc + 16, "branch_pc": pc + 32,
        "branch_rule": "signed H698 return > 0 advances to H699",
        "nonpositive_resume_pc": negative, "nonpositive_reads_mailbox": False,
        "positive_resume_pc": pc + 44, "h699_pc": pc + 56, "h699_result_word_pc": pc + 76,
        "h699_clears_mailbox_to": -1, "first_action_branch": branch, "source_edge_neighborhoods": next_ops,
        "boundary": "recipient behavior uses source/running evidence stated per site; signed return is not a menu action",
    }


def render(base, sites):
    comparisons = {"lte": "≤", "gte": "≥", "equal": "="}
    cells = []
    for site in sites:
        gate = site["first_action_branch"]
        terms = " 且 ".join(f'动作 {comparisons[t["signed_action_compare"]]} {t["constant"]}' for t in gate["tests_all_true"])
        cells.append(base.tr([
            base.escape(site["scene"]) + f' @{site["pc"]}', f'@{site["nonpositive_resume_pc"]}', f'@{site["h699_pc"]}',
            base.escape(f'{terms}去 @{gate["match_pc"]}，其余去 @{gate["miss_pc"]}。'),
            base.escape(site["receiver_zh"] + "。" + site["player_behavior_zh"]),
        ], f'{Path(site["scene"]).stem}-{site["pc"]}'))
    body = [
        "<h1>OT 原系统输入分派</h1>",
        "<p>18 个 H698 均在 11 个系统模块。原脚本让出以后调用 H698，"
        "检查有符号返回值。大于零才从 H699 取原动作，其他结果直接走该站自己的原路径。"
        "H699 一次取出邮箱动作并清成 −1。若邮箱原为空，读到的仍是 −1。</p>",
        "<p>原 H698 调时钟后分派给当前原控件。分派是否推进与实际取出的动作码分开。"
        "普通选择的可用行先取得按下捕获。原控件受理松开时先写行读位，再写选择动作。"
        "跳场选项、标题、配置、存读档等各按所在脚本解读动作。</p>",
        base.table(("原 H698", "返回≤0", "返回>0 后的 H699", "取动作后的第一处分支", "该处原用途及证据范围"), cells),
        "<h2>原程序验证范围</h2>",
        "<p>18 个原站都实际运行了无活动接收者的原分派并取得 −1。"
        "另在原 0x449850 返回边界供给 0 和 1，逐站验证原指令分别绕过或读取 H699。"
        "测试先放入标记动作，停在原消费前，验证邮箱保持或清空。"
        "已证的原控件帧、被收动作后续和待核的物理输入按各用点保留。</p>",
        '<p><a href="原位.jsonl">逐位机读稿</a> · <a href="原程序回执.json">54 案原 VM 回执</a> · '
        '<a href="版本.json">固定版本和来源</a></p>',
    ]
    return base.layout("OT 原系统输入分派", "".join(body))


def build():
    legacy = runpy.run_path(str(OT / "全篇-r01/生成核验.py"))
    base = legacy["load_base"]()
    pinned = {path: checked(path, fingerprint) for path, fingerprint in PINS.items()}
    scope = json.loads(pinned[CENSUS])
    require(scope["native_vectors"]["698"] == {"by_role": {"system_code": 18}, "module_count": 11}, "OT H698 scope differs")
    raw = [r for r in map(json.loads, pinned[SOURCE_LIST].splitlines()) if r["function"] == "H698"]
    require({(r["scene"], r["pc"]) for r in raw} == set(ROLES) and len(raw) == 18, "Unexpected H698 triage keys")
    builder = runpy.run_path(str(OT / "生成逐场.py"))
    codec = runpy.run_path(str(builder["CODEC"]))
    modules = {}
    for item in raw:
        name, expected = item["scene"], item["source_sha256"]
        if name not in modules:
            require(expected == scope["corpus"][name]["sha256"], f"Independent static source fingerprint differs: {name}")
            data = checked(builder["SOURCE"] / name, expected)
            modules[name] = codec["parse_container"](data, name)
    sites = [read_site(item, modules[item["scene"]], codec["decode"]) for item in raw]
    runtime_path = HERE / "原程序核验.py"
    receipt = runpy.run_path(str(runtime_path))["build"](sites)
    require(len(receipt["records"]) == 18 and sum(len(r["outcomes"]) for r in receipt["records"]) == 54,
            "Original VM sample counts differ")
    artifacts = {
        "原位.jsonl": "".join(base.jstr(r) + "\n" for r in sites),
        "原程序回执.json": json.dumps(receipt, ensure_ascii=False, indent=2) + "\n",
        "导演稿.html": render(base, sites),
        "版本.json": "",
    }
    link_count = legacy["check_links"](base, HERE, artifacts)
    manifest = {
        "schema": "vn-ot-system-input-pump/1", "version": "ot-system-input-pump-r01",
        "counts": {"original_sites": len(sites), "original_system_modules": len(modules), "original_VM_samples": 54,
                   "full_native_dispatcher_inactive_samples": 18, "controlled_return_dispatcher_samples": 36},
        "native_entry": {"H698": "0x4209a0", "actual_dispatch": "0x449850",
                         "manager": "0x5032f0", "time_choice_flag": "0x503869",
                         "timer_import_if_nonzero": "0x4ed468", "timer_import_if_zero": "0x4ed234",
                         "H699": "0x4209d0", "mailbox": "0x5034ac"},
        "inputs": {base.relative(path): value for path, value in PINS.items()},
        "probe": {"file": runtime_path.name, "sha256": digest(runtime_path.read_bytes())},
        "checked_navigation_links": link_count,
        "files": {name: digest(text.encode("utf-8")) for name, text in artifacts.items() if name != "版本.json"},
        "source_boundary": "Original container, H698 entry with real inactive-manager branch, and original SOB VM source branches. "
                           "Active recipient tests reuse only explicitly cited original control cases. Unobserved widget action maps are not inferred.",
    }
    artifacts["版本.json"] = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    return manifest, artifacts


def main():
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--preview", action="store_true")
    args = parser.parse_args()
    manifest, artifacts = build()
    if args.write:
        require(not (HERE / "版本.json").is_file(), "This version is frozen")
    if not args.preview:
        for name, value in artifacts.items():
            path, encoded = HERE / name, value.encode("utf-8")
            if args.write:
                path.write_bytes(encoded)
            else:
                checked(path, digest(encoded))
    print(json.dumps({"sha256": digest(artifacts["版本.json"].encode("utf-8")), **manifest["counts"]}))


if __name__ == "__main__":
    main()
