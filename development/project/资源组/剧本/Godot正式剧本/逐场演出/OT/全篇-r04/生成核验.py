"""发布能直接打开生效机稿的 OT 全篇目录。"""

from argparse import ArgumentParser
import json
from pathlib import Path
import runpy
from urllib.parse import quote


HERE = Path(__file__).resolve().parent
OT = HERE.parent
PRIOR = OT / "全篇-r03"
PRIOR_HASH = "bc0bfbf919edc687c074bb4b8318a3173b58136f1de3509450551ff00d92db61"
VERSION = "ot-whole-source-r04"


def source():
    prior = runpy.run_path(str(PRIOR / "生成核验.py"))
    checked = prior["checked"]
    manifest = json.loads(checked(PRIOR / "版本.json", PRIOR_HASH))
    index = manifest["effective_index"]
    rows = list(map(json.loads, checked(PRIOR / index, manifest["files"][index]).splitlines()))
    return prior, manifest, rows


def from_prior(path):
    return path if Path(path).parts[0] == ".." else f"../{PRIOR.name}/{path}"


def generate():
    prior, manifest, rows = source()
    check, checked, digest = (prior[k] for k in ("require", "checked", "fingerprint"))
    legacy = runpy.run_path(str(OT / "全篇-r01/生成核验.py"))
    base = legacy["load_base"]()
    rule_file = manifest["shared_rule_addendum"]
    rules = json.loads(checked(PRIOR / rule_file, manifest["files"][rule_file]))
    resolved_rules = from_prior(rule_file)
    output, live_rows, director_rows = {}, [], []
    for row in rows:
        scene = row["scene"]
        live = {**row, "machine": from_prior(row["machine"]), "director": from_prior(row["director"]),
                "machine_version": row["version"], "rule_addendum": None, "inlined_rule_source": None}
        observe = row["rule_addendum"]
        if observe:
            check(observe == rule_file and scene in rules["all_H491_menus"], f"Unexpected menu supplement: {scene}")
            machine = prior["effective_machine"](scene)
            check(machine["menu"]["h491_pc"] == rules["all_H491_menus"][scene], f"Menu H491 anchor differs: {scene}")
            live["machine"] = f"机器/{Path(scene).stem}.json"
            live["machine_version"] = VERSION
            live["inlined_rule_source"] = resolved_rules
            output[live["machine"]] = base.jstr(machine) + "\n"
        live_rows.append(live)
        director_rows.append({**live, "rule_addendum": observe})
    check(len(live_rows) == 413 and set(rules["all_H491_menus"]) ==
          {r["scene"] for r in live_rows if r["inlined_rule_source"]} and len(output) == 24,
          "Published original menu scope differs")
    rendered = prior["director_index"](base, director_rows, manifest["catalog_version"], rules["ordinary_choice_mouse"])
    old_welcome = "序章和首章采用更新后的场头原条件。其余 411 场沿用全篇 r02，点开场页时目录保留在原标签。"
    check(rendered.count(old_welcome) == 1, "Frozen directory introduction differs")
    rendered = rendered.replace(old_welcome, "每行机读稿直接打开该场的完整生效 JSON。24 个普通菜单机稿已合入共用鼠标确认规则。")
    rendered = rendered.replace(f'href="{quote(rule_file)}">共用规则增补', f'href="{quote(resolved_rules)}">共用规则依据')
    output["导演稿.html"] = rendered
    output["场景索引.jsonl"] = "".join(base.jstr(row) + "\n" for row in live_rows)
    output["版本.json"] = ""
    links = legacy["check_links"](base, HERE, output)
    publication = {
        "schema": "vn-ot-whole-source-director-overlay/2",
        "version": VERSION, "parent": {"version": from_prior("版本.json"), "sha256": PRIOR_HASH},
        "catalog_version": manifest["catalog_version"], "scene_roles": manifest["scene_roles"],
        "counts": {**manifest["counts"], "direct_effective_menu_records": 24},
        "effective_index": "场景索引.jsonl", "direct_effective_menu_scenes": list(rules["all_H491_menus"]),
        "inlined_rule_source": {"file": resolved_rules, "sha256": manifest["files"][rule_file]},
        "reuse_policy": "每行 machine 直指完整生效 JSON，director 指向既有导演页。inlined_rule_source 只记录依据。",
        "files": {name: digest(text.encode("utf-8")) for name, text in output.items() if name != "版本.json"},
        "checked_navigation_links": links,
        "acceptance": manifest["acceptance"],
    }
    output["版本.json"] = json.dumps(publication, ensure_ascii=False, indent=2) + "\n"
    return prior, publication, output


def effective_machine(scene):
    prior, _, prior_rows = source()
    checked, check = prior["checked"], prior["require"]
    publication = json.loads((HERE / "版本.json").read_bytes())
    index = publication["effective_index"]
    current_rows = map(json.loads, checked(HERE / index, publication["files"][index]).splitlines())
    row = next((r for r in current_rows if r["scene"] == scene), None)
    check(row is not None, f"Unknown OT scene: {scene}")
    if row["machine_version"] == VERSION:
        target = row["machine"]
        return json.loads(checked(HERE / target, publication["files"][target]))
    original = next(r for r in prior_rows if r["scene"] == scene)
    check(row["machine"] == from_prior(original["machine"]) and not original["rule_addendum"],
          f"Unmaterialized prior menu or divergent path: {scene}")
    return prior["effective_machine"](scene)


def main():
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--scene", help="read the same effective machine JSON reached from the director index")
    args = parser.parse_args()
    if args.scene:
        print(json.dumps(effective_machine(args.scene.lower()), ensure_ascii=False))
        return
    prior, publication, files = generate()
    check, checked, digest = (prior[k] for k in ("require", "checked", "fingerprint"))
    if args.write:
        check(not (HERE / "版本.json").exists(), "This version is frozen")
    for name, content in files.items():
        path, data = HERE / name, content.encode("utf-8")
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        else:
            checked(path, digest(data))
    print(json.dumps({"version": VERSION, "sha256": digest(files["版本.json"].encode("utf-8")),
                      "scene_links": 413, "direct_menu_records": publication["counts"]["direct_effective_menu_records"],
                      "checked_navigation_links": publication["checked_navigation_links"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
