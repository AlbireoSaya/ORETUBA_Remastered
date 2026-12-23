"""Read-only validation of the five menu captions, plus the historical HIY checks."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
LEGACY = HERE / "check.py"
if hashlib.sha256(LEGACY.read_bytes()).hexdigest() != "cff0e82a0fab4e0f657c34c91b0686c2693b4ccc4cb3985f093b66eb1378db0b":
    raise ValueError("legacy checker changed")
spec = importlib.util.spec_from_file_location("menu01", LEGACY)
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
read, need, pin = old.read, old.need, old.pin
U, S, RUNS = old.U, old.S, old.RUNS
MENU, INDEX, SLOT = old.MENU, old.INDEX, old.SLOT
PROBE = "inspection/menu/menu_labels_probe.gd"
NEW = "29789a28808478b09817a1baf8226f581ec9cf43a2dc785d98a3bbe39d0eb3de"
SLOT_SHA = "62adbc74d57320bb551a6cf71952897ac8f1ea67e926c3f61fa1cbf128417b14"
CAPTIONS = {117: "叉腰点颊", 312: "伸臂张掌", 313: "垂臂张掌", 145: "屈指靠近下巴", 149: "屈指靠近下巴"}
SHIFTS = [(4, -1), (4, 1), (3, 1), (0, -1), (0, 1), (1, -1), (1, 1), (2, 1)]


def sources(parse, prior_sheet):
    pin(HERE / "receipt.json", "3bf93ba252617efc0a0c06afb8662a2de9e074237665c09a57f82b0e594607f1")
    prior = read(HERE / "receipt.json")
    s = prior["sources"]
    pin(HERE / "base-0d659045.gd.txt", s["added"][MENU])
    pin(U / "inspection/body/base-4fd365ca.gd.txt", s["slot"])
    pin(U / old.TEST, s["probe"])
    pin(U / "gateway/freeze.json", s["listen_manifest"])
    pin(U / "gateway/check.py", s["listen_checker"])
    pin(S / "证据/全量制作/冻结清单.sha256", s["base_manifest"])
    pin(S / "project" / INDEX, s["index"])
    pin(S / "project" / MENU, s["catalogue_base"])
    pin(U / "project" / SLOT, SLOT_SHA)
    pin(RUNS.parent / "inspection/menu/labels01/catalogue.gd", NEW)
    pin(U / PROBE, "08d4e1d39e11da26ec9139e7a988f4eafd7dc91e0acaa6985ec3e2a6a86f6461")
    project = U / "project"
    live = {p.relative_to(project).as_posix(): old.sha(p)
            for p in (project / "motion/gateway").rglob("*") if p.is_file()}
    # A successor sheet can supply its preserved 36ac45ff source separately.
    # Never claim validation of the newer sheet in that historical mode.
    if prior_sheet is not None:
        sheet = "motion/gateway/sheet.gd"
        saved = (U / prior_sheet).resolve()
        need(saved.is_relative_to(U.resolve()) and sheet in live, "sheet archive must be under speech")
        live[sheet] = pin(saved, s["unchanged"][sheet])
    need(live == {**s["unchanged"], MENU: NEW} and not (project / INDEX).exists(), "gateway overlay")
    # Reuse only the reference and private evidence readers. sources() in the
    # historical checker intentionally requires its original live menu and slot.
    need(old.captures() == prior["retire01"] and old.reference() == prior["reference"], "HIY reference")
    need(old.runtime("retire02", s, prior["reference"]) == prior["runtime"], "HIY private evidence")
    if parse:
        sys.path.insert(0, str(old.TEMP / "gateway/parser"))
        from gdtoolkit.parser import parser
        for p in (project / MENU, U / PROBE):
            parser.parse(p.read_text("utf8"))
    return prior, live


def reviewed(rows):
    signed = RUNS.parent / "inspection/body/sight-images.json"
    pin(signed, "3796685b8eabecd24ea9307bba184a2baeb8c56c6aaf9b41bad9d1efc42d6437")
    images = read(signed)
    plan = {}
    for part in ("02", "03", "05"):
        path = U / f"inspection/body/sight/{part}.json"
        pin(path, images["plan"][part]["hash"])
        plan.update({r["n"]: r for r in read(path)["rows"]})
    expected = {}
    for n, title in CAPTIONS.items():
        g = plan[n]
        for frame in g["frames"]:
            batch, name = frame.split("/")
            pin(RUNS / frame, images["evidence"][batch]["files"][name])
        group = {k: r.get("sha256") or r.get("recipe_id")
                 for k, r in rows.items() if r["pose_id"] == g["pose_id"]}
        need(list(group) == g["members"] and all(rows[k]["pose"] == g["pose"] for k in group), g["id"])
        expected[g["pose_id"]] = [g["pose"], title, group]
    text = (U / "project" / MENU).read_text("utf8")
    table = re.search(r"const POSE_TEXT := (\{.*?\n\})", text, re.S).group(1)
    need(json.loads(re.sub(r",\s*}", "}", table)) == expected, "identity or source pins")
    need(all(rows[k]["pose"] == "背手" for k in plan[203]["members"]), "kin02a")
    return expected


def original_keys(rows, key):
    # Walk the prior branch order, preferring the old labels below each
    # destination. max() keeps the first issued variant on an equal score.
    fields = ("actor_id", "outfit", "camera", "pose_id", "id")
    rank = ("actor", "outfit", "camera", "pose", "face")
    active = rows[key]
    for depth, step in SHIFTS:
        groups = {}
        for k, r in rows.items():
            if all(r[f] == active[f] for f in fields[:depth]):
                groups.setdefault(r[fields[depth]], []).append(k)
        i = list(groups).index(active[fields[depth]])
        choices = list(groups.values())[(i + step) % len(groups)]
        def score(k):
            return sum(1 << (len(rank) - j) for j in range(depth + 1, len(rank))
                       if rows[k][rank[j]] == active[rank[j]])
        yield key if key in choices else max(choices, key=score)


PINS = {
    "labels01": {
        "actual.json": "ba30d234a03d12043a039f684b6af0f73892c74779843c894020c87ce056ba07",
        "result.json": "653e96887ca84ad2c2d3fd9dc519e350c1908f9f7660ef4f30e05df940eef9c1",
        "probe.json": "4ae4fdf5616e0d3b64660f1cbb5fa04902172bc836df6bc23d39f12191692944",
        "godot.log": "12d3d179eb02f4f4aaecaf7193046a39f29391b80344961eadfadf9fccb3c711",
    },
    "labels02": {
        "actual.json": "c31437bb51ab82b5ca6bb53b875770e04f6813b7e7c455e05abdc991d9a7abce",
        "result.json": "939fd721dc77156a0eabf1efc66c0512169169a4740e822563405567eacfd2ae",
        "probe.json": "931e11c34c99bec19e5f4eed95a52dbe36e78ed90fb88d029907c5a5309f5351",
        "godot.log": "12d3d179eb02f4f4aaecaf7193046a39f29391b80344961eadfadf9fccb3c711",
    },
}


def private_run(label, prior, live):
    run = RUNS / label
    for name, digest in PINS[label].items():
        pin(run / name, digest)
    actual, result, probe = [read(run / f"{name}.json") for name in ("actual", "result", "probe")]
    t = result["terminal"]
    need(t["desktop_mode"] == "private" and t["desktop_closed"] and t["cleanup_ok"] and
         t["returncode"] == 0 and result["source_unchanged"] and not result["errors"] and
         not probe["errors"] and probe["window"] == [1440, 1080], "private run")
    case = "menulabels,displaylabels" if label == "labels02" else "menulabels"
    need(actual["case"] == case and actual["helpers"][PROBE] == old.sha(U / PROBE), "probe")
    for k, digest in {**live, SLOT: SLOT_SHA}.items():
        need(actual["overlay"]["overlay"][k] == digest == result["after"][k], k)
    report = probe["details"]["menulabels"]
    need(report["catalogue"] == result["after"][INDEX] == prior["sources"]["index"], INDEX)
    need(report["ok"] and not report["failures"] and report["checks"] == 6073, "menu assertions")
    need(all(report[k] == count for k, count in prior["reference"]["counts"].items()), "counts")
    for sample, record in probe["records"].items():
        pin(run / f"{sample}.png", record["png"])
    return probe


def replay(prior, live):
    candidate = private_run("labels01", prior, live)
    probe = private_run("labels02", prior, live)
    need(candidate["details"] == probe["details"], "overlay vs candidate")
    report = probe["details"]["menulabels"]
    rows = {r["id"]: r for r in read(S / "project" / INDEX)["portraits"]}
    table = reviewed(rows)
    for case in prior["reference"]["cases"]:
        rows[case["id"]]["pose_id"], rows[case["id"]]["pose"] = case["shown"]
    cases = report["cases"]
    need([c["id"] for c in cases] == [k for _, _, by_id in table.values() for k in by_id]
         and len(cases) == 11, "reviewed IDs")
    for case in cases:
        k = case["id"]
        token = rows[k]["pose_id"]
        _, title, by_id = table[token]
        need((case["pose_id"], case["title"], case["members"]) == (token, title, list(by_id)), k)
        need(case["keys"] == list(original_keys(rows, k)), k + " keyboard")
        widths = case["widths"]
        need(len(widths) == 3 and all(0 < w <= limit for w, limit in zip(widths, (179, 290, 290))), k)
    titles = {c["id"]: c["title"] for c in cases}
    for sample, query in (("labels-hiy", "屈指靠近下巴"), ("labels-pon", "张掌")):
        record = probe["records"][sample]
        need(candidate["records"][sample] == record, sample + " sheet")
        need(record["query"] == query and record["items"] == [k for k in rows if query in titles.get(k, "")],
             sample)
    stage_ids = {"live-cit": "cit01m", "live-hiy": "extra_hiy_002_v275", "live-pon": "pon01h",
                 "live-pon-k": "pon01k"}
    for sample, code in stage_ids.items():
        record = probe["records"][sample]
        state = record["state"]
        stage = state["stage"]
        k = "portrait:" + code
        need(record["id"] == state["id"] == stage["id"] == stage["target"] == k, sample)
        need(stage["ready"] and not stage["error"] and stage["pose"] == rows[k]["pose_id"], sample)
        query = state["query"]
        need(query and query in titles[k] and
             record["matches"] == [i for i in rows if query in titles.get(i, "")], sample)
    return {"catalogue": NEW, "stage_ids": list(stage_ids.values()), "prior_checks": prior["runtime"]["checks"], "checks": report["checks"],
            "groups": len(table), "keyboard_targets": len(cases) * len(SHIFTS), "titles": titles,
            "max_widths": [max(w) for w in zip(*(c["widths"] for c in cases))]}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--parse", action="store_true", help="also parse the two GDScripts with local gdtoolkit")
    cli.add_argument("--archived-sheet", type=Path, help="historical 36ac45ff sheet under speech only")
    args = cli.parse_args()
    result = replay(*sources(args.parse, args.archived_sheet))
    result["sheet"] = "archive only, current sheet untested" if args.archived_sheet else "live 36ac45ff"
    print(json.dumps(result, ensure_ascii=False, indent=2))
