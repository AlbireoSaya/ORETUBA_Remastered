"""Replay the final small-highlight trial or reconstruct any of its four predecessors."""
from pathlib import Path
from importlib.util import spec_from_file_location, module_from_spec

HERE = Path(__file__).resolve().parent
spec = spec_from_file_location("pale_prior", HERE.parent / "reflection-r06/replay.py")
prior = module_from_spec(spec)
spec.loader.exec_module(prior)
sha, require = prior.sha, prior.require
COMPLETE = "8b4c52392c06159e787c05443cee7e1b0fdb2f7d1fc6e18ebcc9f881036bdbdd"
THREE = {"portrait:asu01b": 10, "portrait:extra_asu_050_v385": 8, "portrait:extra_hiy_003_v167": 6}
VERSIONS = dict(prior.VERSIONS, complete=COMPLETE)


def apply_spots(data):
    return prior.step(data, prior.PALE, COMPLETE, THREE, 28)


def rebuild(data, target):
    require(sha(data) in VERSIONS.values() and target in VERSIONS.values(), "Unknown version")
    if sha(data) == COMPLETE:
        data = apply_spots(data)
    baseline = prior.rebuild(data, prior.PALE)
    return apply_spots(baseline) if target == COMPLETE else prior.rebuild(baseline, target)


if __name__ == "__main__":
    prior.run(rebuild, VERSIONS)
