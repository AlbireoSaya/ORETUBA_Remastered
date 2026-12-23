"""Install the bounded, reviewed media modules on the ordinary r04 preparation."""
from collections import Counter
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
OTV = HERE.parent
U = OTV.parents[1]
S = Path(r"X:\E盘暂存\codex借用\临时\unified-semantics-20261114\otv-20261121")
BASE = OTV / "common-entry-r04"
BGM = OTV / "semantics-bgm-normal-r01"
ENDING = OTV / "semantics-misaki-ending-r01"
BGM_EVIDENCE = S / "bgm-normal-r01"
ENDING_EVIDENCE = S / "ending-movie-normal-r01"
ROUTE = S / "route-coverage-r01/data/route-scope.json"
BASE_FRONTEND_SHA = "832c3b18a10172ba279afadec4703a16e64e37b107ae03f505e0c4e8ee9ccdce"


DEPS = {
    BASE / "profile.json": "4dec6b96e30f6531052b08f02e68bb4e557c5861276c4e39d28994792177cff7",
    BASE / "prepare.py": "54bc9729c1ffb46420ba98130a13e2683366b693993135ffcd3025c4edde6b80",
    BASE / "scope_guard.tjs": "baee97420e4c079e1d80240b4fdc790e2f49c5dec56e78851a1ae29a5b474fa5",
    OTV / "adapter.tjs": "9c74525f334d69c069ec6e92c4b07dbbb05dd78c5cad9fbe0472ad1f72fbf01b",
    OTV / "runtime/ui_audio.tjs": "1c21b7c6ca8c6532c9a424087b92cf4b90a96cb605b04f26c4619dda5083780b",
    OTV / "runtime/otv_movie_task_adapter.tjs": "31bf168a452b05f7fca7ce5741b7e948b599a14406fd139ad6f1845688d60595",
    U / "game/unified_host.tjs": "d811bdad14fb5d45bd8267deddaddfbf3b53896a7c03a517a502b86ac456834f",
    BGM / "install.py": "6c69f108ad35e988cded90ddfdcf56f20850efbd164a833f6f9d99f704b4b7c3",
    BGM / "bgm_task.tjs": "de5b21c6018130470dedb23895c4cfd430c8160b65ae51898b004dc76e355d32",
    BGM / "media.json": "1472a985f8697a6847b69464b10975ee6b4178ec9ad2246aae9bafd3d9444ea4",
    ENDING / "install.py": "edb0685e6785c2481781fd03832257c103dd1f19dc72fdae2bf3541624962ce5",
    ENDING / "ending_movie.tjs": "8640ea0858c4414cdded83615f4da056f1348918e989792e9d29cc7e9caf933e",
    ROUTE: "04b063cb0a051e7ae43cb1d7f7245dae3f9e26d312821ed20e8c98a6c326b3f8",
    BGM_EVIDENCE / "source-all-div.json": "0c021bf067d723a0f917fc17d335dcffcf07f904f515bb7b6573b11ab3144677",
    BGM_EVIDENCE / "manifest-r01.json": "764ab783c4f5293bb1a69b3086c0413be75f3ecd7d50f7d758bc5f91de0ab711",
    ENDING_EVIDENCE / "manifest-baseline.json": "4b0b9416409ce3a13f93a90c8f07d3861d3426b3d1090e6133a561b7f3cdd996",
    ENDING_EVIDENCE / "manifest-replay.json": "af9686c37c55a33ebcc637eff47e26c6828ada762a63577b3b935be025ad7c37",
    ENDING_EVIDENCE / "source-sites.json": "cbb88e35d0b25fc4fd583d31d49902980065502505310d85b3a82d7dd62a37dc",
    ENDING_EVIDENCE / "media-samples.json": "551fa3c079ddb85e40a148db98932ba3f653dfdba11ad6922369a4d9aa9ef1e7",
    S / "m09-normal-lineage-r01/input-binding-r01/psv-input.json": "681148763bacce8b285c2667e9de69289fe65a0033017455e86f27a7975baf33",
}


TASK_HEADER = re.compile(r'%\[\s*id:\s*(\d+),\s*name:\s*"(Task[0-9]+)",\s*task_type:\s*"([A-Za-z_]+)",\s*line:\s*(\d+),\s*props:')
PROP = re.compile(r'%\[\s*k:\s*"([A-Za-z][A-Za-z_0-9]+)",\s*v:\s*("(?:[^"\\\r\n]|\\.)*")')
SOURCE_SHA = re.compile(r'\bsource:\s*%\[[^\r\n]*?\bsha256:\s*"([a-f0-9]{64})"')
ENDING_FIELDS = {
    "M09_01": ("Task6360", "Task6370", "Task6380", "Task6390", "Task6400", "Task6420"),
    "M09_02": ("Task490",),
}


def digest(path):
    with path.open("rb") as stream:
        sha = sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, obj):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(obj, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def replace_count(source, needle, inserted, count=1):
    if source.count(needle) != count:
        raise ValueError("Changed ordinary r05 insertion point: " + needle)
    return source.replace(needle, inserted)


def scope():
    route = read(ROUTE)
    frozen = read(BGM_EVIDENCE / "source-all-div.json")
    bgm = {scene: {"sha": route["original_sources"][scene]["sha256"], "tasks": {}}
           for scene in sorted(route["M"]["members"])}
    assert len(bgm) == 27
    for site in frozen["sites"]:
        scene = site["scene"]
        if site["scope"] != "M":
            assert (scene, site["task"], site["kind"]) == ("S01_14J2", "Task990", "BgmStop")
            continue
        entry = bgm[scene]
        assert entry["sha"] == site["source_sha256"] and site["task"] not in entry["tasks"]
        params = site["params"]
        assert set(params) == ({"Div", "BGM"} if site["kind"] == "BgmPlay" else {"Div"})
        task = {"name": site["task"], "node": site["node"], "line": site["line"], "kind": site["kind"], "div": params["Div"]}
        if site["kind"] == "BgmPlay":
            task["cue"] = params["BGM"]
        entry["tasks"][site["task"]] = task
    assert Counter(t["kind"] for scene in bgm.values() for t in scene["tasks"].values()) == {"BgmPlay": 83, "BgmStop": 92}
    raw_ending = read(ENDING_EVIDENCE / "source-sites.json")["scenes"]
    ending = {sc: {"sha": raw_ending[sc]["sha256"], "tasks": {t["task"]: t for t in raw_ending[sc]["tasks"]
                                                           if t["task"] in required}}
              for sc, required in ENDING_FIELDS.items()}
    for sc, sites in ending.items():
        assert sites["sha"] == bgm[sc]["sha"] and set(sites["tasks"]) == set(ENDING_FIELDS[sc])
    return bgm, ending


def cache_for(roots, scene):
    overlay = Path(roots["sceneOverlay"]) / "scene_library/scenes" / f"{scene}.tjs"
    candidate = overlay if overlay.is_file() else Path(roots["library"]) / "scenes" / f"{scene}.tjs"
    return candidate


def read_cache(path, expected):
    raw = path.read_bytes()
    body = raw.decode("utf-8-sig")
    source_match = SOURCE_SHA.search(body[:1200])
    if not source_match or source_match.group(1) != expected:
        raise ValueError("Reviewed OTV source identity differs in " + str(path))
    headers = list(TASK_HEADER.finditer(body))
    result = {}
    for i, header in enumerate(headers):
        task_id, name, kind, line = header.groups()
        if kind not in {"BgmPlay", "BgmStop", "MoviePlay", "MovieStop", "TimeWait", "SpriteBG", "NextScene", "End", "FadeIn", "Window"}:
            continue
        end = headers[i+1].start() if i+1 < len(headers) else len(body)
        props = {}
        for key, literal in PROP.findall(body[header.end():end]):
            props.setdefault(key, json.loads(literal))
        result[name] = (int(task_id), int(line), kind, props)
    return result, sha256(raw).hexdigest()


def check_cache(roots, bgm, ending):
    checked = {}
    for scene, entry in bgm.items():
        path = cache_for(roots, scene)
        rows, sha = read_cache(path, entry["sha"])
        if {name for name, (_, _, kind, _) in rows.items() if kind in {"BgmPlay", "BgmStop"}} != set(entry["tasks"]):
            raise ValueError("Reviewed BGM use points differ in " + scene)
        for name, site in entry["tasks"].items():
            node, line, kind, props = rows[name]
            expected = {"Div": site["div"]}
            if "cue" in site:
                expected["BGM"] = site["cue"]
            if (node, line, kind) != (site["node"], site["line"], site["kind"]) or "Wait" in props \
                    or any(not re.fullmatch(r"-?[0-9]+", props.get(k, "")) or int(props[k], 10) != v
                           for k, v in expected.items()):
                raise ValueError(f"Reviewed BGM arguments differ: {scene} {name}")
        for name, site in ending.get(scene, {}).get("tasks", {}).items():
            node, line, kind, props = rows[name]
            if (node, line, kind) != (site["node"], site["line"], site["kind"]) or any(
                    props.get(k, "").strip('"') != str(v).strip('"') for k, v in site["fields"].items()):
                raise ValueError(f"Reviewed ending arguments differ: {scene} {name}")
        checked[scene] = {"path": str(path), "sha256": sha, "original_source_sha256": entry["sha"]}
    return checked


def movie_identity(roots):
    expected = read(ENDING_EVIDENCE / "media-samples.json")["targetSha256"]
    movie = next((Path(roots[name]) / "ED_misaki.mp4" for name in ("movies", "moviesExtra")
                  if (Path(roots[name]) / "ED_misaki.mp4").is_file()), None)
    if movie is None or digest(movie) != expected:
        raise ValueError("Reviewed Movie 7 payload is absent or changed")
    return {"id": 7, "path": str(movie), "sha256": expected, "bytes": movie.stat().st_size}


def compose(front, tjs, bgm_install, ending_install, bgm, ending):
    front = bgm_install.install(front)
    front = replace_count(front, "if(OtvBgmNativeDispatch(t)) return;", "if(OtvR05BgmDispatch(t)) return;", count=2)
    front = replace_count(front, "\tOtvBgmNativeCancel();",
                          "\tOtvBgmNativeCancel();\n\tOtvR05CancelBgmRestoreTickets();")
    front = ending_install.install(front)
    front = replace_count(front, 'if(OTV_CLOSING || OTV_SCENE === null || OTV_SCENE.id != "M09_01") return false;',
                          'if(OTV_CLOSING || !OtvR04SameSource("M09_01",OTV_R05_ENDING_SOURCES["M09_01"])) return false;')
    progress = {"M09_01": ending["M09_01"]["tasks"]["Task6420"], "M09_02": ending["M09_02"]["tasks"]["Task490"]}
    scope_values = {"OTV_R05_BGM_SITES": bgm, "OTV_R05_ENDING_PROGRESS": progress,
                    "OTV_R05_ENDING_SOURCES": {sc: row["sha"] for sc, row in ending.items()}}
    prelude = "".join(f"var {key} = {tjs(value)};\n" for key, value in scope_values.items())
    guard = (HERE / "scope_guard.tjs").read_text("utf-8-sig")
    return prelude + guard + "\n" + front + "\nOtvMisakiEndingSetProgressSink(OtvR05EndingProgress);\nOtvR05AttachMovieInput();\n"


def prepare(fresh_runtime_dir, request):
    for path, expected in DEPS.items():
        if digest(path) != expected:
            raise ValueError("Reviewed OTV media input changed: " + str(path))
    base = load_module(BASE / "prepare.py", "otv_r05_r04")
    bgm_install = load_module(BGM / "install.py", "otv_r05_bgm")
    movie_install = load_module(ENDING / "install.py", "otv_r05_ending")
    result = base.prepare(fresh_runtime_dir, request)
    run = Path(fresh_runtime_dir)
    front = run / "otv_task_scene_frontend.tjs"
    if digest(front) != BASE_FRONTEND_SHA:
        raise ValueError("Ordinary r04 installed frontend differs from reviewed baseline")
    bgm, ending = scope()
    roots = result["resourceRoots"]
    cache = check_cache(roots, bgm, ending)
    movie = movie_identity(roots)
    tjs = load_module(OTV / "common-entry-r02/prepare.py", "otv_r05_frontend_serialization").tjs
    candidate = compose(front.read_text("utf-8-sig"), tjs, bgm_install, movie_install, bgm, ending)
    media = bgm_install.prepare_assets(run)
    temp = front.with_suffix(".r05.tmp")
    with temp.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(candidate)
    temp.replace(front)
    write(run / "otv-common-media-r05.json", {
        "schema": "otv-ordinary-media-composition/1", "base_frontend_sha256": BASE_FRONTEND_SHA,
        "installed_frontend_sha256": digest(front), "cache_proofs": cache, "bgm_sites": bgm, "bgm_media": media,
        "legacy_bgm_fallback": "outside closed M-site scope and before native acquisition with a live legacy buffer or fade",
        "ending_sites": ending, "movie_media": movie, "ordinary_keyboard_mouse_bound_to_movie_skip": False,
        "reviewed_resolved_movie_action_port": "OtvMisakiEndingRequestMovieSkip",
        "mapped_input_event": {"kind": "movieSkip", "edge": ["down", "up"], "default_physical_binding": False},
        "inputs": [{"path": str(path), "sha256": expected} for path, expected in DEPS.items()],
    })
    return result
