"""Install two scoped, independently reviewed changes on the ordinary r03 prepare path."""
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
OTV = HERE.parent
BORROWED = Path(r"X:\E盘暂存\codex借用\临时\unified-semantics-20261114\otv-20261121")
EYE = OTV / "semantics-eye-mode-one-r01"
SPRITE = BORROWED / "misaki-task-r01"
BASE = OTV / "common-entry-r03"
EYE_SCOPE = BORROWED / "review-mode-one-normal-r01/install-scope.json"
SPRITE_SOURCE = SPRITE / "source-evidence-r01.json"
DEPENDENCIES = {
    BASE / "profile.json": "e7822999da0e163e46b35c019b5e13c9cb1245e68fb5435954520528b57038a9",
    BASE / "prepare.py": "809fbe7acafc042a548d6fbe0d34b2e5fd85ad8cc7a32d45bfc8ecfc7f2828f9",
    EYE / "install.py": "ec37fdcad76bbe00eeac110ebb53fbf5bfe268bd9adccd48256515d859c2635f",
    EYE / "eye_mode_one.tjs": "b976c9e30df5e1dec7eabe288f42038e5f6f58a1ffa45b4df2057374ee350f22",
    EYE_SCOPE: "a7d46831c8b2bad16fb41df0a5da4b8b63586753e6e7517ace944665f553bef9",
    SPRITE / "spritebs_frontend_hooks.py": "3242c3e94d7cc28ac62bb4f4a10881e46b3bbbddfedbe94fc68dc16315124b28",
    SPRITE / "spritebs_stage.tjs": "93d9eae1079d5ce6f89c94924e351e28fe45a4d58ab79b2af19ec8abf414742e",
    SPRITE_SOURCE: "9ae22e08c7c7763db0e13449e8b2574ed9e72be7dfa96c1f333251a840e9fa69",
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_json(path):
    return json.loads(path.read_text("utf-8-sig"))


def allowed_sites():
    eye = {}
    for row in read_json(EYE_SCOPE)["entries"]:
        if row["in_M"]:
            eye[row["scene"]] = {"scene": row["scene"], "sha": row["source_sha256"],
                                 "name": row["task"], "line": row["line"], "kind": "EyeCatch",
                                 "image": row["image"], "next": row["ordinary_next"]}
    assert len(eye) == 11
    original = read_json(SPRITE_SOURCE)
    tasks = original["tasks"]

    def evidence_site(number):
        raw = tasks[str(number)]
        return {"name": f"Task{number}", "line": raw["line"], "kind": raw["type"]}, {
            prop["key"]: prop["value"] for prop in raw["props"]}

    previous, prior_props = evidence_site(120)
    stage, stage_props = evidence_site(130)
    effect, effect_props = evidence_site(140)
    adopt, adopt_props = evidence_site(150)
    previous.update(priority=prior_props["Priority"], texture=prior_props["Texture"])
    x, y = stage_props["Position"]
    stage.update(texture=stage_props["Texture"], priority=stage_props["Priority"],
                 x=x, y=y, fade=stage_props["FadeIn"])
    effect["number"] = effect_props["EffectNumber"]
    adopt.update(selector=adopt_props["Type"], time=adopt_props["Time"])
    pair = {"scene": "M01_01", "sha": original["sourceSha256"], "previous": previous,
            "stage": stage, "effect": effect, "adopt": adopt}
    return eye, pair


def replace_once(frontend, anchor, replacement):
    if frontend.count(anchor) != 1:
        raise ValueError("Changed OTV installation anchor: " + anchor)
    return frontend.replace(anchor, replacement)


def compose(frontend, tjs, eye_install, sprite_install, eye, pair):
    frontend = eye_install.install(frontend)
    frontend = replace_once(frontend, "if(OtvModeOneStart(t)) return;",
                            "if(OtvR04ModeOneApplies(t) && OtvModeOneStart(t)) return;")
    frontend = sprite_install.install(frontend)
    frontend = replace_once(frontend, "if(OtvBsCanStage(t, p))",
                            "if(OtvR04SpriteStageApplies(t,p) && OtvBsCanStage(t, p))")
    frontend = replace_once(frontend, "\t\tOtvBsAdopt(t);",
                            "\t\tif(OtvR04SpriteAdoptionApplies(t)) OtvBsAdopt(t);")
    scope = "var OTV_R04_MODE_ONE = " + tjs(eye) + ";\nvar OTV_R04_SPRITE_PAIR = " + tjs(pair) + ";\n"
    return scope + (HERE / "scope_guard.tjs").read_text("utf-8-sig") + "\n" + frontend


def bind_atlases(run, eye_install):
    asset_dir = Path("assets/otv/images/eyecatch")
    shared = BORROWED / "mode-one-normal-r01/runs/early05/resource-task/cache/resources" / asset_dir
    local = run / "resource-task/cache/resources" / asset_dir
    local.mkdir(parents=True, exist_ok=True)
    bindings = []
    for selector, (resource_id, filename, expected) in eye_install.ATLAS.items():
        existing = shared / filename
        if existing.is_file():
            if digest(existing) != expected:
                raise ValueError("Reviewed SystemData atlas cache changed: " + str(existing))
            os.link(existing, local / filename)
            bindings.append({"selector": selector, "resource_id": resource_id,
                             "source": str(existing), "path": str(local / filename), "sha256": expected})
    if len(bindings) != len(eye_install.ATLAS):
        return {"shared_links": bindings, "archive_fallback": eye_install.prepare_assets(run)}
    return {"shared_links": bindings, "archive_fallback": []}


def prepare(fresh_runtime_dir, request):
    for path, expected in DEPENDENCIES.items():
        if digest(path) != expected:
            raise ValueError("Reviewed OTV input changed: " + str(path))
    base = load_module(BASE / "prepare.py", "otv_r04_reviewed_r03")
    eye_install = load_module(EYE / "install.py", "otv_r04_eye_install")
    sprite_install = load_module(SPRITE / "spritebs_frontend_hooks.py", "otv_r04_sprite_install")
    prepared = base.prepare(fresh_runtime_dir, request)
    run = Path(fresh_runtime_dir)
    front = run / "otv_task_scene_frontend.tjs"
    old_sha = digest(front)
    eye, pair = allowed_sites()
    transformed = compose(front.read_text("utf-8"), base.load_r02().tjs,
                          eye_install, sprite_install, eye, pair)
    atlas = bind_atlases(run, eye_install)
    temp = front.with_suffix(".r04.tmp")
    with temp.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(transformed)
    temp.replace(front)
    proof = {"schema": "otv-ordinary-composition/1", "base_frontend_sha256": old_sha,
             "installed_frontend_sha256": digest(front), "mode_one": eye,
             "sprite_pair": pair, "atlas": atlas,
             "inputs": [{"path": str(path), "sha256": expected} for path, expected in DEPENDENCIES.items()]}
    with (run / "otv-combined-entry.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(proof, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return prepared

