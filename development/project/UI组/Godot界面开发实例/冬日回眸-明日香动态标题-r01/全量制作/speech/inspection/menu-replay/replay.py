"""Read-only replay of menu labels01/02 with the archived slot and sheet."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

CHECK = Path(__file__).resolve().parents[1] / "menu/check_labels.py"
PIN = "f01834d4ec1e3e010371d3b95836cdda88a6bec03d012c276af088abffbf15aa"


def replay(parse=False):
    sys.dont_write_bytecode = True
    if hashlib.sha256(CHECK.read_bytes()).hexdigest() != PIN:
        raise ValueError("menu checker version changed")
    spec = importlib.util.spec_from_file_location("menu_labels", CHECK)
    menu = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(menu)
    archive = menu.RUNS.parent / "inspection/body/face04/slot.gd"
    sheet = Path("inspection/status-id/base-36ac45ff.gd.txt")
    original = menu.U / "project" / menu.SLOT
    menu.pin(archive, "62adbc74d57320bb551a6cf71952897ac8f1ea67e926c3f61fa1cbf128417b14")
    sheet_sha = menu.pin(menu.U / sheet, "36ac45ff1b3081188592a9add8b970b5725e08db989783d5d8a0a9813c70ce66")

    # Both privately loaded checkers read the historical source through this
    # root. The original SLOT key still identifies each real run receipt.
    class ReplayRoot(type(Path())):
        def __truediv__(self, part):
            path = super().__truediv__(part)
            return archive if path == original else path

    menu.U = menu.old.U = ReplayRoot(menu.U)
    menu.need(menu.U / "project" / menu.SLOT == archive, "slot was not redirected")
    result = menu.replay(*menu.sources(parse, sheet))
    result.update(scope="historical only, current slot and sheet untested",
                  slot_archive=menu.SLOT_SHA, sheet_archive=sheet_sha)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--parse", action="store_true", help="also run the original optional GDScript parse")
    print(json.dumps(replay(cli.parse_args().parse), ensure_ascii=False, indent=2))
