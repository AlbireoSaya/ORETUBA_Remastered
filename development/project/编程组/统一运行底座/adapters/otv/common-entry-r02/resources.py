"""Locate fixed OTV resource indexes after the Galgame workspace move."""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OTV = HERE.parent
PROGRAM = OTV.parents[2]
WORKSPACE = PROGRAM.parents[2]
BORROWED = WORKSPACE.parent.parent / "E盘暂存/codex借用"


def current_path(value):
    path = Path(value)
    for previous, current in ((Path(r"E:\ZCode Workspace\Galgame"), WORKSPACE),
                              (Path(r"D:\E盘暂存\codex借用"), BORROWED)):
        if path.is_relative_to(previous):
            return current / path.relative_to(previous)
    return path


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main():
    sys.dont_write_bytecode = True
    service = load_module("otv_resource_service", PROGRAM / "工具/otv_resource_demand_service.py")
    service.D_CONFIG = current_path(service.D_CONFIG)
    config = service._load_runtime_config()
    service._RUNTIME_CONFIG = config
    service.INDEX = current_path(config["index"])
    service.AUDIO_INDEX = current_path(config["audio_index"])
    service.MATERIALIZER = current_path(config["materializer"])
    service.DEFAULT_SHARED_ROOTS = [current_path(v) for v in config["shared_roots"]]
    original_index = service.load_index
    original_materializer = service.import_module

    def load_index(path, expected_sha=""):
        index = original_index(path, expected_sha)
        index["roots"] = {k: str(current_path(v)) for k, v in index["roots"].items()}
        return index

    def load_materializer(path, name):
        materializer = original_materializer(path, name)
        materializer.MEDIA = str(current_path(materializer.MEDIA))
        materializer.CRICODECS = str(current_path(materializer.CRICODECS))
        return materializer

    service.load_index = load_index
    service.import_module = load_materializer
    return service.main()


if __name__ == "__main__":
    raise SystemExit(main())
