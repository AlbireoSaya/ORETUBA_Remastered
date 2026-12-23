"""Run a reusable read-only Godot execution Store against full scenes and immutable text roots."""

import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from merge_body import (HERE, ROOT, encode, materialized_scene,
                        open_inputs, pack_supplements, require, sha, source_id)

HOST = ROOT / "临时/Godot-build16-r04-素材接入-r01/chapter"
GODOT = ROOT / "工具/Godot便携/4.7.2-stable/Godot_v4.7.2-stable_win64_console.exe"
MANIFEST = HOST / "formal_data/执行稿/r07/manifest.json"
PROBE = HERE / "readback_probe.gd"
CUE_SCENES = {"s01_01a.sob", "s01_02a.sob"}
COMPLETE_SAMPLES = {"s01_10c.sob", "s02_07a1.sob", "s03_12a.sob", "s04_24a.sob", "s04_26c.sob"}


def write_pack(directory, manifest, entries):
    directory.mkdir()
    subset = []
    for item, scene in entries:
        file = directory / item["file"]
        file.parent.mkdir(parents=True, exist_ok=True)
        content = encode(scene)
        file.write_bytes(content)
        subset.append({**item, "sha256": sha(content)})
    initial = next(scene for item, scene in entries if item["scene"] == "s01_01a.sob")
    entry = {"source": initial["source"], "scene": initial["scene"], "step": initial["entry"]}
    result = directory / "manifest.json"
    result.write_bytes(encode({"schema": manifest["schema"], "entry": entry, "scenes": subset}))
    return str(result)


def read_text_sha(ref):
    with (ROOT / ref["file"]).open("rb") as stream:
        stream.seek(ref["offset"])
        raw = stream.read(ref["length"])
    require(sha(raw) == ref["sha256"], "Source text window changed in probe")
    return sha(json.loads(raw)["zh"].encode("utf-8"))


def report_output(plan, working):
    app = working / "appdata"
    app.mkdir()
    env = {**os.environ, "APPDATA": str(app), "LOCALAPPDATA": str(app), "USERPROFILE": str(app)}
    args = [str(GODOT), "--headless", "--audio-driver", "Dummy", "--path", str(HOST / "project"),
            "--log-file", str(working / "engine.log"), "--script", str(PROBE), "--", str(plan)]
    run = subprocess.run(args, env=env, capture_output=True, timeout=90, check=False,
                         creationflags=subprocess.CREATE_NO_WINDOW)
    if run.returncode != 0:
        raise RuntimeError((run.stdout + b"\n" + run.stderr).decode("utf-8", errors="replace"))
    return run.stdout.decode("utf-8", errors="replace").strip()


def run():
    order, items, versions, _, base = open_inputs(MANIFEST)
    contract_path = HERE / "合并输入.json"
    contract = json.loads(contract_path.read_bytes())
    stage_cases = {r["scene"] for r in order if r["scene"] in contract["sparse_changes"]}
    included = stage_cases | CUE_SCENES | COMPLETE_SAMPLES
    with TemporaryDirectory(prefix="只读复验-", dir=HERE) as leaf:
        working = Path(leaf)
        packed_text = working / "release_text"
        release_refs = pack_supplements(contract, packed_text)
        workspace_scene, preview_scene, release_scene, cases = [], [], [], []
        for index in order:
            scene = index["scene"]
            if scene not in included:
                continue
            item = items[scene]
            plain = materialized_scene(versions, index, MANIFEST, item)
            preview = materialized_scene(versions, index, MANIFEST, item, preview_normal=True)
            release = materialized_scene(versions, index, MANIFEST, item, release_refs=release_refs)
            workspace_scene.append((item, plain))
            preview_scene.append((item, preview))
            release_scene.append((item, release))
            patch = contract["sparse_changes"].get(scene, {})
            native = [{"step": s["id"], "site_id": s["source_site_id"], "h462_pc": s["origin"]["site"]["offset"],
                       "zh_sha256": read_text_sha(s["line_ref"])} for s in patch.get("native_line_steps", [])]
            edges = [{"from": e["legacy_edges"][0],
                      "steps": [*(source_id(scene, pc) for pc in e["h462_pcs"]), e["legacy_edges"][1]]}
                     for e in patch.get("supplement_edges", []) if e["adapter"] == "certified_normal_edge"]
            cases.append({"scene": scene, "native": native, "preview_edges": edges,
                          "legacy_count": len(plain["original_dialogue"]["by_old_step"]),
                          "cue_regression": scene in CUE_SCENES})
        result = working / "result.json"
        plan = working / "plan.json"
        plan.write_bytes(encode({
            "base": str(MANIFEST), "workspace_text_root": str(ROOT), "packed_text_root": str(packed_text),
            "candidate": write_pack(working / "candidate", base, workspace_scene),
            "preview": write_pack(working / "preview", base, preview_scene),
            "release": write_pack(working / "release", base, release_scene),
            "cue_directory": str(HOST / "formal_data"), "scenes": cases, "result": str(result),
        }))
        console = report_output(plan, working)
        output = json.loads(result.read_bytes())
        output.update({"boundary": "Actual official project ExecutionStore and SessionCues in SceneTree headless; no game scene, visible window, input, or save initiated.",
                       "source_merge_sha256": sha(contract_path.read_bytes()),
                       "formal_data_manifest_sha256": sha(MANIFEST.read_bytes()),
                       "godot_console": str(GODOT), "console": console,
                       "reader_sha256": {f: sha((HOST / "project" / f).read_bytes()) for f in
                                         ("formal/vendor/execution_store.gd", "formal/session_cues.gd")},
                       "packed_text_bytes": (packed_text / "ot-r05-body/supplement.jsonseq").stat().st_size,
                       "complete_scene_samples": sorted(COMPLETE_SAMPLES)})
    return output


if __name__ == "__main__":
    output = run()
    path = HERE / "Godot-读取回执.json"
    content = encode(output)
    if path.exists():
        require(path.read_bytes() == content, "Godot reader receipt differs from frozen evidence")
    else:
        with path.open("xb") as f:
            f.write(content)
    print(output["totals"])

