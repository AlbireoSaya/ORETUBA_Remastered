"""Apply the independently reported source-route corrections to the frozen reader."""

import argparse
import hashlib
import re
import runpy
from collections import Counter
from pathlib import Path


HERE = Path(__file__).resolve().parent
R01 = HERE.with_name("路线与读本-r01")
R02 = HERE.with_name("路线与读本-r02")
R01_SHA = "8e8d92dff664954feb87026bdb8a6ed36030392b6a94aa2d9aec4df637245da4"
R02_SHA = "dbb1c03f262e8512d9ae405842fcf3e03e642c0d1437000eba93b39a97f98f3b"
REVIEW_SHA = "1163aed254d31a48bc1255e47a272f440e0f16fc9038dd7240648b9112869428"
R01_PROSE_SHA = "2818009fe22fba746b22b4355f74e79d4c791c0b3a48c1109cd64dae0e883191"


def verified(audit, path, expected):
    audit["check"](audit["sha"](path) == expected, f"Frozen input differs: {path}")
    return path


def previous(audit, directory, expected):
    receipt = audit["load"](verified(audit, directory / "固定回执.json", expected))
    return {name: verified(audit, directory / name, digest) for name, digest in receipt["outputs_sha256"].items()}


def fix_misaki(audit, routes):
    workspace = audit["PROJECT"].parents[1]
    path = workspace / "临时/ISSUE-20261011-02/four-source-preservation-20261025-01/OTV-original/S01_14I"
    seam = audit["load"](audit["ORIGINAL"] / "otv-20261121/public-content-coverage-r02/seam-contract.json")
    gate = seam["gate"]["otv"]
    psv_sha = "a4cea742e0f274d672b93dc0f14a2d6d8e4b22f89c16c59050bb577d560df71a"
    raw = verified(audit, path, psv_sha).read_bytes()[gate["start"]:gate["end"]]
    # Match only actual parameters. Original CP932 includes commented comparator/value variants.
    script = raw.decode("cp932").replace("\r", "")
    fields = dict(re.findall(r'^\s*:(FlagName|Operator|Param|NextTag)\s+"?([^"\n]+)"?\s*$', script, re.M))
    fields = {name: val.strip() for name, val in fields.items()}
    audit["check"](fields == gate["attributes"] and "[Task2280]" in script, "PSV source switch differs")
    audit["check"]((gate["task"], gate["start"], gate["end"]) == ("Task2280", 47125, 47307),
                   "PSV original switch interval differs")
    routes["OTV"]["original_gate"] = {
        "source": "OTV", "scene": "S01_14I", "task": gate["task"], "coordinate": "PSV_BYTE",
        "offset": gate["start"], "end": gate["end"], "line": gate["line"], "fields": fields,
        "source_bytes": audit["file_ref"](path, psv_sha),
        "predecessor_context": seam["gate"]["otv_required_actual_predecessor_on_scope"],
        "approved_for": "Original control evidence for the required history, not a new product scene.",
    }


def fix_aya(audit, routes):
    original = audit["ORIGINAL"]
    root = audit["PROJECT"].parents[1] / "工程/我们没有翅膀R/语料/R版SCRIPT"
    truth_sha = "3984fc2bfe7d82de9ec565debcec654e313c289a85485dc2b45fa7cd379e9d90"
    truth = original / "otr-20261121/late-entry/r01/source-truth.json"
    cases = audit["load"](verified(audit, truth, truth_sha))
    r05i = root / "s04_05i.tob"
    offset, end = 25833, 26109
    menu_hash = hashlib.sha256(r05i.read_bytes()[offset:end]).hexdigest()
    audit["check"](menu_hash == "6a2596385378fad5c06eae9fa4297d9ad6b3587b750181a35e3579b581149f6c",
                   "R05I source row-flag opcode changed")
    for case in cases["menu_rowflag"]:
        flags = case["args"]
        enabled = bool(flags["1"] & flags["2"] & flags["3"]) and flags["763"] != 0
        audit["check"](case["flags"] == [0, int(not enabled), 0, 0, 0] and case["record_sha256"] == menu_hash,
                       "OTR05I row gate contradicts source case")
    audit["check"](len(cases["menu_rowflag"]) == 20, "OTR05I original row-flag case count differs")
    eligibility = {"source": "OTR", "scene": "s04_05i.tob", "coordinate": "TOB", "record": offset, "record_end": end,
                   "record_sha256": menu_hash, "opcode": 19, "row": 1,
                   "requires_bitwise_and_nonzero": [1, 2, 3], "requires_nonzero": 763,
                   "preserved_existing_prompt_state_on_restore": True,
                   "case_count": len(cases["menu_rowflag"]), "source_cases": audit["file_ref"](truth, truth_sha),
                   "source_bytes": audit["file_ref"](r05i)}
    fence, = [row for row in routes["OTR"]["project_fences"] if row["step"]["args"]["phase"] == "pair_public_menu"]
    fence["step"]["args"]["native_r_menu"]["row_eligibility"] = eligibility
    routes["OTR"]["original_05i_row_gate"] = eligibility

    counts = Counter()
    raw_r = (root / "s04_06j1.tob").read_bytes()
    for case in cases["j1_cache"]:
        args = case["args"]
        expected = 0 if not args["v763"] else 1 if args["v757"] | args["v758"] else 2 if not args["v766"] else 3
        assignment, = [row for row in case["records"] if row.get("boundary") == "header_first_assignment_before_native58"]
        tail = case["records"][-1]
        observed = (tail["pc"], tail["next_source"], tail["return_offset"])
        audit["check"](expected == case["sample"] == assignment["cache718"] and tail["opcode"] == 8 and
                       (case["target"], case["body"]) == observed[1:] and
                       hashlib.sha256(raw_r[tail["pc"]:tail["end"]]).hexdigest() == tail["record_sha256"],
                       "Original R06J1 exit differs from verified source truth")
        counts[(expected, *observed)] += 1
    audit["check"](counts == {(0, 8459, "s03_16a", 1162): 8, (1, 8570, "s04_06k", 218): 6,
                              (2, 8681, "s04_06l", 130): 1, (3, 8792, "s03c_06a", 434): 1},
                   "Original R06J1 case matrix changed")
    routes["OTR"]["original_06j1_exits"] = [
        {"cache718": cache, "record": record, "scene": scene + ".tob", "body_offset": body, "source_cases": count}
        for (cache, record, scene, body), count in sorted(counts.items())
    ]
    overlay, = [row["exit"] for row in routes["OTR"]["product_overlays"] if row["scene"] == "s04_06j1.sob"]
    zero = overlay["args"]["tail_cases"][0]
    audit["check"]((zero["cache718"], zero["record"], zero["native"]["scene"], zero["target"]["scene"])
                   == (0, 8459, "s03_16a.tob", "s03_16a.sob"), "OTR cache0 overlay no longer matches")
    zero["target_offset"] = 1162
    zero["original_near_point_cases"] = counts[(0, 8459, "s03_16a", 1162)]
    zero["source_case_status"] = "Original loaded-object exit witnessed; same-session product handoff remains unverified."


def fix_np(audit, routes):
    condition = routes["NP"]["menu_dispatch"]["condition_proof"]
    proof = audit["ORIGINAL"] / "np-vm-semantics/next-loader-r01/native-jc-lt-r01.json"
    verified(audit, proof, condition["sha256"])
    audit["check"](condition["sha256"] == "c552472a7ef29fc2598219bbf153465239cfa4661c600a759f831350b68a3816",
                   "NP controller evidence no longer matches review")
    condition["path"] = proof.as_posix()


def render_routes(audit, path, routes, ot_version):
    content = path.read_text(encoding="utf-8")
    gate = routes["OTV"]["original_gate"]
    second_row = routes["OTR"]["original_05i_row_gate"]
    zero = routes["OTR"]["original_06j1_exits"][0]
    np = routes["NP"]["menu_dispatch"]["condition_proof"]["path"]
    replacements = {
        "# 五源路线与逐场导演稿 r01": "# 五源路线与逐场导演稿 r03",
        "(统一素材差量.json)": "(../路线与读本-r01/统一素材差量.json)",
        "OT 前章 12 场和《鹰志与小鸠》及后继 5 场使用专项导演稿，其余沿 ot-r01。":
            f"OT 413 场接 {ot_version} 的全篇导演稿，首章和《鹰志与小鸠》的 17 个专项页可按原场打开。",
        "原 S01_14G 的 Task2280 比较 asu_pts 小于 4。":
            f'原 {gate["scene"]} 的 {gate["task"]}@{gate["offset"]} 比较 asu_pts 小于 {gate["fields"]["Param"]}。'
            f'{gate["predecessor_context"]} 是此前路径的前驱。',
        "R 的行 1 原门依 G1&G2&G3，":
            f'R@{second_row["record"]} 的行 1 门要求 G1 & G2 & G3 非零并且 G{second_row["requires_nonzero"]} 非零，',
        "06J1 另有缓存 0 的 R 原具名出口，现有夹具未给具体原装入正文偏移。":
            f'06J1 缓存 {zero["cache718"]} 的原指令 @{zero["record"]} 在 {zero["source_cases"]} 个原 CPU 受控近点中'
            f'实际选择同版预载对象 R 原 {Path(zero["scene"]).stem.upper()}@{zero["body_offset"]}。同访次 OT 公共接棒仍需实际回执。'
            "这条补证与正式图中的六条原边各有自己的记录。",
        "取消、后续自然路线和末尾可操作性仍待录。":
            f"取消已有原 BP 与 PE 的静态证据，原窗口取消、后续自然路线和末尾可操作性仍待录。 [负返回原证](<{np}>)",
    }
    for old, new in replacements.items():
        audit["check"](content.count(old) == 1, f"Reviewed reader clause changed: {old}")
        content = content.replace(old, new)
    return content.encode()


def navigation(audit, base):
    inputs = audit["load"](HERE / "导航来源.json")
    ot_dir = audit["SCENES"] / inputs["ot_full_dir"]
    source = verified(audit, ot_dir / "版本.json", inputs["ot_full_manifest_sha256"])
    release = audit["load"](source)
    records = audit["lines"](base["逐场.jsonl"])
    ot_rows = [row for row in records if row["source"] == "OT"]
    audit["check"](len(ot_rows) == 413, "OT denominator differs")
    for row in ot_rows:
        stem = Path(row["scene"]).stem
        reader, machine = f"各场/{stem}.html", f"机器/{stem}.json"
        old_machine = audit["load"](HERE / row["machine"]["path"])
        new_machine = audit["load"](ot_dir / machine)
        audit["check"](audit["scene_id"](new_machine) == row["key"] and
                       new_machine["source_sha256"] == old_machine["source_sha256"], "OT source changed")
        row["version"] = release["version"]
        row["source_reader"] = audit["file_ref"](ot_dir / reader, release["files"][reader])
        row["machine"] = audit["file_ref"](ot_dir / machine, release["files"][machine])
    markup = audit["make_html"](records).decode()
    for directory in ("第一章-r03", "鹰志与小鸠-r01"):
        markup = markup.replace(f">{directory} 原位", f">{directory} 专项导演稿")
    markup = markup.replace('href="统一素材差量.json"', 'href="../路线与读本-r01/统一素材差量.json"')
    return release["version"], {"索引.html": markup.encode(), "逐场.jsonl": audit["output_lines"](records)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()
    audit = runpy.run_path(str(R01 / "复算.py"))
    r01, r02 = previous(audit, R01, R01_SHA), previous(audit, R02, R02_SHA)
    reviewed_md = verified(audit, R01 / "路线核对.md", R01_PROSE_SHA)
    workspace = audit["PROJECT"].parents[1]
    verified(audit, workspace / "工程记录/2026-11-28_对于五源路线与逐场读本r01及r02的独立审查.md", REVIEW_SHA)
    routes = audit["load"](r01["路线对账.json"])
    fix_misaki(audit, routes)
    fix_aya(audit, routes)
    fix_np(audit, routes)
    ot_version, files = navigation(audit, r02)
    files["路线核对.md"] = render_routes(audit, reviewed_md, routes, ot_version)
    files["路线对账.json"] = audit["output_json"](routes)
    files["固定回执.json"] = audit["output_json"]({
        "review_sha256": REVIEW_SHA, "prior_route_receipt": R01_SHA, "prior_reader_receipt": R02_SHA,
        "navigation_selector_sha256": audit["sha"](HERE / "导航来源.json"),
        "outputs_sha256": {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()},
    })
    for name, raw in files.items():
        path = HERE / name
        if args.generate:
            path.write_bytes(raw)
        else:
            verified(audit, path, hashlib.sha256(raw).hexdigest())
        print(name, len(raw), audit["sha"](path))


if __name__ == "__main__":
    main()
