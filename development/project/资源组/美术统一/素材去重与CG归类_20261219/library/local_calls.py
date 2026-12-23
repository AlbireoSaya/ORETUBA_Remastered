"""Validate only the two approved BG88E placements. A scene's rating is never changed."""
from __future__ import annotations

from functools import lru_cache
from gallery import DATA, Q, check, digest, parse, rel

REPORT = Q / "scenery_evidence/bg88e.json"
RUN = DATA / "执行稿/r07/scenes/OTA-60f8732fb9610a2ec83e.json"
COMPILED = DATA / "ota-compiled-r01/scenes/OTA-60f8732fb9610a2ec83e.json"
SELECTIONS = DATA / "image-library/scenes/OTA-a2282887f7bfc5e2ef3809f9.json"
CALLS = Q / "links/calls.jsonl"

PINS = {
    REPORT: "4e626eaf1dbe3eafdbfc665fb26f0c6b2c67a82f2bb9c5021c11436e61e44cfd",
    RUN: "a70a83cb208c353b5bbb38d3b1b79099faab18446d2f14bd8122a5e40b543958",
    COMPILED: "e94ee5478f306b5a2a3a4e3094be7b167aacef85682d9ca257f09e2c42621001",
    SELECTIONS: "e50112d7028b754073bbc2fb8b95b323da642097b33375b9a28a2608c3d9c6f3",
    CALLS: "49c76eecdd0577815e5889618311c70193edc1e24a21fd6f798a3d0f452aaaad",
}
LOCATION = "ota:pic.lpk:bg88e.elg"
SCENE = "OTA:50_1"
PLACEMENT = "post_last_local_range"


@lru_cache(maxsize=1)
def placements():
    for path, expected in PINS.items():
        check(digest(path) == expected, ("changed local-call evidence", rel(path)))
    proof = parse(REPORT.read_bytes())
    selected = parse(SELECTIONS.read_bytes())["selections"]
    execution = parse(RUN.read_bytes())["steps"]
    compiled = parse(COMPILED.read_bytes())
    origin = parse(CALLS.read_bytes().splitlines()[proof["call_row"]])
    check(proof["scope"] == "only_listed_background_calls" and proof["preview_ok"] is False
          and proof["source_key"] == origin["asset_key"] == LOCATION and proof["scene"] == SCENE,
          "local proof scope")
    check([(i, x["id"]) for i, x in enumerate(compiled["steps"])
           if x["id"] in ("ota:50_1:19558", "line-63", "ota:50_1:20651", "line-67")]
          == [(467, "ota:50_1:19558"), (468, "line-63"), (495, "ota:50_1:20651"), (496, "line-67")],
          "compiled resume instructions")
    check([execution[i]["id"] for i in (169, 180)] == ["line-63", "line-67"], "legacy resume instructions")
    check([i for i, item in enumerate(selected) if item["request"]["asset_key"] == LOCATION] == [80, 89]
          and len(proof["calls"]) == len(origin["calls"][SCENE]) == 2, "unexpected background calls")
    for i, call in enumerate(proof["calls"]):
        pc, step, pos = call["native_site"], call["step"], call["selection"]
        compiled_pos, control = [(650, 55), (697, 64)][i]
        request = {"source": "OTA", "scene": "50_1", "asset_key": LOCATION,
                   "site": f"tob:{pc}", "use_id": call["use_id"]}
        item = selected[pos]
        check(item["request"] == request | {"role": "background_image"}
              and item["evidence"]["native_identity"] == proof["native_identity"]
              and compiled["native_controls"][control]["step"]["media"] == request
              and origin["calls"][SCENE][i] == [request["site"], "background_image",
                                                str(call["use_id"]), f"586/selections/{pos}"],
              "original background site")
        ins = compiled["steps"][compiled_pos]
        check(ins["id"] == compiled["original_pc_to_step"][str(pc)] == f"ota:50_1:{pc}"
              and ins["origin"]["site"]["offset"] == pc and ins["command"] == "ota.chapter_visual"
              and ins["args"]["parameters"][0]["control_or_resource"] == r"PIC\BG88E.ELG"
              and execution[step]["command"] == "stage.background"
              and execution[step]["id"] == call["step_id"]
              and execution[step]["media"]["product_asset"] == call["product_asset"]
              and compiled_pos > 496 and step > 180 and pc > 20651, "post-resume location")
    return proof


def specific_call(key, link, visual, gallery):
    age = visual.get("age_evidence") or {}
    if age.get("exception") != PLACEMENT or age.get("scene") != SCENE:
        return False
    proof = placements()
    target = next((t for t in proof["targets"] if t["key"] == key), None)
    if not target or any(v != link[k] for k, v in target.items()):
        return False
    if any(visual[f] != target[f] for f in ("path", "key", "sha256")):
        return False
    ranges = gallery.rating["scenes"][SCENE]["ranges"]
    return (visual["kind"] == "background" and visual["people"] == [] and visual["person_count"] == 0
            and visual.get("trial_excluded") is True and visual.get("preview_ok") is True
            and visual.get("review") is False and visual.get("age_gate") == link["age_gate"] == "all_ages"
            and link.get("selected_gate", link.get("gallery_gate")) == "all_ages"
            and link["source_keys"] == [LOCATION] and link["visits"] == [SCENE]
            and age.get("source_key") == LOCATION and age.get("picture") == proof["picture"]
            and age.get("art_id") == proof["art_id"] and age.get("call_row") == proof["call_row"]
            and (key.startswith("g:") or age.get("selected_scene") == SCENE)
            and age.get("window") == proof["placement_scope"]
            and [x["resume"] for x in ranges] == ["ota:50_1:19558", "line-63", "ota:50_1:20651", "line-67"])
