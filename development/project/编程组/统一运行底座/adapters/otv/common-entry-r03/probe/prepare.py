"""Install the existing bounded input-only scene driver in a fresh probe."""
import importlib.util
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRIVER = """
var OTVProbeBootSource=OtvUnifiedBoot;
function OtvProbeBoot()
{
    OTVProbeBootSource();
    if(OTV_STATE!="running" || OTV_SCENE.id!="S04_03E") return;
    OtvUExec("otv_prefix_fastinput_safe.tjs");
    var stop=OTV_TEST_DRIVE.stop_scene;
    if(OtvPrefixFastInstall(stop, "S04_03E", 2)!=1)
        throw "S04_03E existing input driver refused";
    OtvUOwn(OtvPrefixFastTimer, "timer");
}
OtvUnifiedBoot=OtvProbeBoot;
"""


def prepare(fresh_runtime_dir, request):
    path = HERE.parent / "prepare.py"
    spec = importlib.util.spec_from_file_location("otv_ordinary_parse_production", path)
    production = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(production)
    seed = request.pop("previous_probe_cache", "")
    result = production.prepare(fresh_runtime_dir, request)
    if seed:
        source = Path(seed)
        dest = Path(result["resourceRoots"]["demandCache"])
        links = 0
        for path in sorted(source.rglob("*")):
            if path.is_file():
                to = dest / path.relative_to(source)
                to.parent.mkdir(parents=True, exist_ok=True)
                os.link(path, to)
                links += 1
        (Path(fresh_runtime_dir) / "resource-cache-reuse.json").write_text(
            json.dumps({"read_only_seed": str(source), "linked": links}, indent=2) + "\n",
            encoding="utf-8")
    frontend = Path(fresh_runtime_dir) / "otv_task_scene_frontend.tjs"
    candidate = frontend.read_text("utf-8")
    patch = frontend.with_suffix(".probe.tmp")
    with patch.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(candidate + DRIVER)
    patch.replace(frontend)
    return result
