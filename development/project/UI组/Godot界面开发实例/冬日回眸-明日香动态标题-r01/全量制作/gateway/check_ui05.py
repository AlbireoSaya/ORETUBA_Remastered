"""Replay the isolated UI-05 evidence. No engine, game, save or network access."""
import argparse
import hashlib
import json

from PIL import Image

from audit import HERE, LAYER, TEMP, digest, dimensions, evidence, inspect, require

PREVIOUS = HERE / "before-ui05"
CASES = TEMP.parent / "release"
PREFETCH = TEMP.parent / "actors/prefetch/r03"
PHASE = HERE.parent / "catalog"
SHEET = "motion/gateway/sheet.gd"
GALLERY = "motion/gateway/gallery.gd"
CATALOG = "motion/catalog/index.json"
OLD = "7710d971f21de5905a98a21b928180bbc7dfd8411fd41cb44ce59f8f654c3670"
BACKUP = "b6f0bc445a88f759d10330fe5a9515f9fd6445306bb0a891bc3a2d649c6bfbeb"
R03 = "4a5d98d751f81fd61dff580da815338a1028d0aa5537c93f2cc129e91ac1784d"
BEFORE = "abcee6ffa9a5284517b30d84a6cfceca3bb405e6af70bba900710e206f66dd34"
COLUMNS = "d7243b1581bf62ad5e6eb79499fedada890eec0aea83d0ffba485bfa9bc9043a"
FIXES = "2800d435a2946353d79831be8ad5435ac15a5e036dd495ec2ca97b7b98c743ea"
SPECIAL = {4: "cg:cg_eri01", 20: "cg:yy_08"}


def read(path, expected=None):
    data = path.read_bytes()
    require(not expected or hashlib.sha256(data).hexdigest() == expected, path)
    return json.loads(data)


def prior(current):
    old = read(HERE / "freeze-ui04.json", OLD)
    saved = read(PREVIOUS / "preserved.json", BACKUP)
    require(saved["evidence"] == old["sample"]["evidence"], "UI-04 run")
    for name, sha in saved["evidence"].items():
        require(digest(CASES / "scale05" / name) == sha, name)
    for name, sha in saved["preserved"].items():
        require(digest(PREVIOUS / name) == sha, name)
    for kind, folder in [("overlay", "project"), ("checks", "gateway")]:
        for name, sha in old[kind].items():
            require(saved["preserved"][f"{folder}/{name}.txt"] == sha, name)
    require(current["originals"] == old["originals"], "base study")
    changed = {name: {"from": sha, "to": current["overlay"][name]}
               for name, sha in old["overlay"].items() if current["overlay"][name] != sha}
    require(set(changed) == {GALLERY, SHEET} and changed[GALLERY]["to"] == R03, "runtime diff")
    require(digest(HERE / "ui05-before-fit/controls.gd.txt") == BEFORE, "before-fit check")
    return old, changed


def run(label, expected):
    root = CASES / label
    r, p = read(root / "result.json"), read(root / "probe.json")
    t = r["terminal"]
    require(t["returncode"] == 0 and t["cleanup_ok"] and not t["timed_out"] and
            t["desktop_mode"] == "private" and t["desktop_owned"] and t["desktop_closed"] and
            not t["errors"] and not t["observer_errors"] and r["source_unchanged"] and
            not r["errors"] and not p["errors"], label)
    for path, sha in expected.items():
        require(r["after"].get(path) == sha, f"{label} / {path}")
    files = ["probe.json", "result.json", "actual.json", "combined.json", "godot.log"]
    return p, {name: digest(root / name) for name in files}


def prefetch(base, proof):
    keys = [GALLERY, *(f"motion/actors/{name}.gd" for name in ("stage", "slot", "drawing", "forecast"))]
    implemented = {k: digest(PREFETCH / k) for k in keys}
    require(implemented[GALLERY] == R03 and all(digest(LAYER / k) == v for k, v in implemented.items()),
            "pre-read candidate r03")
    version = {**base, **implemented, CATALOG: digest(PHASE / "phase02/index.json")}
    p, proof["predict02"] = run("predict02", version)
    q = p["details"]["prefetch"]
    require(q["ok"] and not q["errors"] and q["quit_active"] and "close_prefetch" in p["details"]["cases"],
            "pre-read and active exit")
    require(len(q["pairs"]) == 5 and q["reused_toggles"] == 3 and len(q["retire"]) == 3 and
            all(a["freed"] and a["outstanding"] for a in q["retire"]), "cancel and retire")
    require([a["key"] for a in q["gallery"] if a["used"]] == ["Tab", "A"], "pre-read consumption")
    require(q["memory"][-1]["orphans"] == 0 and q["memory"][-1]["nodes"] == q["memory"][0]["nodes"],
            "node release")
    for pair in q["pairs"]:
        for key in ("hold", "cut", "face", "old_id", "new_id", "vertices"):
            require(pair["plain"][key] == pair["forecast"][key], key)
    d, proof["daily04"] = run("daily04", version)
    daily = d["details"]["daily"]
    trace = daily["trace"]
    require(daily["dropped"] == 0 and [e["key"] for e in daily["events"]] == ["Tab", "A"] and
            abs(daily["events"][0]["wait"] - 0.15) < 1e-6 and len(trace) > 1, "daily input")
    require(all(x["audio"]["playing"] and x["audio"]["voice_id"] == "ASU1159" and
                x["audio"]["mouth"] == x["mouth"] for x in trace), "voice and mouth")
    require(all(a["audio"]["elapsed"] <= b["audio"]["elapsed"]
                for a, b in zip(trace, trace[1:])), "voice reset")
    switched = [(b["goal"], b["us"] - a["us"]) for a, b in zip(trace, trace[1:]) if a["goal"] != b["goal"]]
    require([x[0] for x in switched] == ["portrait:asu02a", "portrait:asu02b"] and
            trace[-1]["shown"] == switched[-1][0], "transition sequence")
    return {"r03": implemented, "catalogue": version[CATALOG], "matched_hold_cut_face": len(q["pairs"]),
            "dispatch_us_plain_then_prefetch": [[x["plain"]["dispatch_us"], x["forecast"]["dispatch_us"]]
                                                  for x in q["pairs"]],
            "reused_toggles": q["reused_toggles"], "retired": len(q["retire"]),
            "voice_trace_rows": len(trace), "tab_input_us": daily["events"][0]["input_us"],
            "auto_change_interval_us": switched[-1][1]}


def labels():
    rows = read(PHASE / "phase03/index.json", COLUMNS)
    delta = read(PHASE / "actor-delta.json", FIXES)
    counts = {}
    seen = set()
    for tab in ("portraits", "cg"):
        aliases = 0
        for row in rows[tab]:
            require(row["eligible"] is True, row["id"])
            for key in [row["id"], *row.get("alias_ids", [])]:
                require(key not in seen, key)
                seen.add(key)
            aliases += len(row.get("alias_ids", []))
        counts[tab] = {"navigation": dimensions(rows[tab], tab), "aliases": aliases}
    groups = {}
    roster = {}
    for row in rows["cg"]:
        require(groups.setdefault(row["group"], row["actor"]) == row["actor"], "split CG group")
        roster.setdefault(row["actor"], []).append(row["id"])
    require(len(groups) == 139 and len(roster) == 28 and
            list(roster.items()) == [(item["actor"], item["ids"]) for item in delta["by_actor"]], "CG hierarchy")
    expected = list(roster.items())
    before, after = [read(CASES / lab / "probe.json")["details"]["controls"]["roster"]
                     for lab in ["roster01", "verify01"]]
    require(before["font"] == after["font"] == "Microsoft YaHei" and
            before["groups"] == after["groups"] == len(groups), "font and groups")
    require(before["terms"] == after["terms"] and len(before["terms"]) == 12 and
            min(before["terms"].values()) > 0, "typed filters")
    require(len(after["clicks"]) == len(before["clicks"]) == len(roster) and
            before["overflow"] == [expected[i][0] for i in SPECIAL] and not after["overflow"], "name fit")
    for index, (label, ids) in enumerate(expected):
        a, b = before["clicks"][index], after["clicks"][index]
        require(a[:4] == b[:4] == [index, ids[0], label, index // 6 * 6] and
                b[5] <= 179 and a[6] == b[6] <= 290, label)
        if index in SPECIAL:
            require(a[1] == SPECIAL[index] and a[4:6] == [18, 180] and b[4:6] == [17, 170], label)
        else:
            require(a == b, label)
    logged, widest, space = after["status"]
    require(logged == 4 * len(rows["cg"]) == 968 and widest <= space == 572, "status area")
    return counts


def compare(name, identity, proof):
    pixels = []
    for label in ("roster01", "verify01"):
        folder = CASES / label
        entry = read(folder / "probe.json")["records"][name]
        frame = entry["state"]["gallery"]
        display = frame["stage"]
        require(frame["id"] == display["id"] == identity and display["ready"] and
                frame["t"] == 0 and frame["paused"] and not frame["audio"], "phase " + name)
        png = name + ".png"
        path = folder / png
        require(digest(path) == entry["png"], png)
        proof[label][png] = entry["png"]
        with Image.open(path) as image:
            require(image.mode == "RGBA" and image.size == (1440, 1080), png)
            pixels.append(memoryview(image.tobytes()).cast("I"))
    name_diff = status_diff = 0
    for index, (before, after) in enumerate(zip(*pixels)):
        if before != after:
            y, x = divmod(index, 1440)
            if 122 <= x < 309 and 189 <= y < 235:
                name_diff += 1
            elif 380 <= x < 952 and 908 <= y < 963:
                status_diff += 1
            else:
                raise RuntimeError(f"Unexpected visual change in {name} at {x}, {y}")
    require(name_diff > 0 and (status_diff > 0) == (identity == SPECIAL[4]), "visual comparison")
    return {"id": identity, "time": 0, "selector": name_diff, "status": status_diff, "elsewhere": 0}


def build(parse):
    current = inspect(parse=parse)
    old, changes = prior(current)
    proof = {}
    prefetched = prefetch(old["overlay"], proof)
    nav = labels()
    previous = dict(old["overlay"])
    previous[GALLERY] = R03
    stage = {**prefetched["r03"], CATALOG: COLUMNS}
    before, proof["roster01"] = run("roster01", {**previous, **stage})
    after, proof["verify01"] = run("verify01", {**current["overlay"], **stage})
    require(before["details"]["controls"]["ok"] and before["details"]["controls"]["checks"] == 192 and
            after["details"]["controls"]["checks"] == 222, "control cases")
    variants = [read(CASES / label / "result.json")["after"] for label in ("roster01", "verify01")]
    delta = {key: [variants[0].get(key), variants[1].get(key)] for key in set(variants[0]) | set(variants[1])
             if variants[0].get(key) != variants[1].get(key)}
    require(set(delta) == {SHEET, "motion/cg/index.json"}, "before and after inputs")
    # The release runner mounts the approved phase catalogue and pruned indices.
    # Record only the sample's hashes, independent of ongoing work by other owners.
    view = {"overlay": current["overlay"], "catalogue": nav,
            "inputs_at_check": {k: variants[1][k] for k in current["inputs_at_check"]}}
    report = evidence("verify01", view)
    report.pop("current_dependencies_changed_since_sample")
    proof["verify01"].update(report.pop("evidence"))
    for label, files in proof.items():
        require(files["combined.json"] == read(CASES / label / "actual.json")["composition"], label)
    pixels = {name: compare(f"gallery-pair-{name:02}", key, proof) for name, key in SPECIAL.items()}
    details = after["details"]
    require(details["exercise"]["ok"] and not details["exercise"]["errors"] and len(details["voices"]) == 34
            and details["silent"]["character_id"] == "y0301" and not details["silent"]["available"]
            and not details["silent"]["playing"] and details["silent"]["mouth"] == 0, "integrated controls")
    for key, player in details["voices"].items():
        require(player["before"]["character_id"] == player["after"]["character_id"] == key and
                player["before"]["playing"] and player["opened"] > 0 and not player["after"]["playing"]
                and player["after"]["mouth"] == 0, key)
    pure, pairs = details["cuts"]["pure"], details["cuts"]["pairs"]
    require(len(pure) == 5 and len(pairs) == 20 and
            {(a, b) for a in pure for b in pure if a != b} == {(p["a"], p["b"]) for p in pairs}, "all cuts")
    for pair in pairs:
        require(len(pair["steps"]) == 10, "cut coverage")
        for number, step in enumerate(pair["steps"], 1):
            n, name, wait, frame, ok = step
            pose = pair["a"] if n < 9 else pair["b"]
            require(n == number and name == "portrait:" + pose and abs(wait - max(0, 9-n)/60) < 1e-6
                    and frame == pure[pose][n] and ok, step)
    report["pure_pose_frames"] = sum(len(p["steps"]) for p in pairs)
    report["voice_start_open_stop"] = len(details["voices"])
    report["silent"] = details["silent"]["character_id"]
    return {
        "task": old["task"], "version": "UI-05", "scope": "Independent gallery controls. Windows samples and enumerated navigation. No story or save integration.",
        "supersedes": {"version": "UI-04", "freeze": OLD, "preserved": BACKUP, "changes": changes},
        "checks": {**current["tools"], "check_ui05.py": digest(HERE / "check_ui05.py"),
                   "ui05-before-fit/controls.gd.txt": BEFORE},
        "originals": current["originals"], "overlay": current["overlay"], "overlay_bytes": current["overlay_bytes"],
        "inputs": {"catalog/phase03/index.json": COLUMNS, "catalog/actor-delta.json": FIXES},
        "catalogue_at_sample": nav, "prefetch": prefetched, "sample": report,
        "roster01_to_verify01": {"changed_inputs": delta, "changed_pixels": {str(k): v for k, v in pixels.items()}},
        "evidence": proof,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--parse", action="store_true", help="also parse scripts using the shared local gdtoolkit")
    cli.add_argument("--freeze", action="store_true", help="write a new immutable UI-05 record once")
    options = cli.parse_args()
    result = build(options.parse)
    path = HERE / "freeze-ui05.json"
    if options.freeze:
        with path.open("x", encoding="utf8", newline="\n") as output:
            output.write(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    if path.is_file():
        require(read(path) == result, "UI-05 snapshot mismatch")
        print("UI-05", digest(path))
    print("overlay", result["overlay_bytes"], "controls", result["sample"]["controls"]["checks"],
          "masks", result["sample"]["unlocks"]["masks"], "pixels", result["roster01_to_verify01"]["changed_pixels"])
