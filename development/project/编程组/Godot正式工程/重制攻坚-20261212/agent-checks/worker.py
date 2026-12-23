"""Internal worker. The entry point is the agent-checks directory."""
from __future__ import annotations

import json
import sys
import time
import traceback
from pathlib import Path
from desktop import HERE, ROOT, RUNS, private


def main():
    desktop = private()
    folder = Path(sys.argv[1]).resolve(strict=True)
    if folder.parent != RUNS or len(folder.name) != 32:
        raise PermissionError("Unexpected report folder")
    args = json.loads(sys.argv[2])
    group = args["group"]
    start = time.monotonic()
    result = {"desktop": desktop, "group": group, "selection": args["scene"], "problems": [], "counts": {}}
    try:
        from wingcheck import digest, restrict_writes
        restrict_writes(folder)
        if group in ("receipts", "receipt-test"):
            import receipts
            if group == "receipts":
                receipts.verify(args, result)
            else:
                receipts.test(result)
        else:
            inspect_data(args, result, group)
        result["sources"] = {p.name: digest(p) for p in sorted(HERE.glob("*.py"))}
    except Exception as e:
        result["problems"].append({"rule": "input." + type(e).__name__, "location": str(e)[:250]})
        result["trace"] = [Path(t.filename).name + ":" + str(t.lineno) for t in traceback.extract_tb(e.__traceback__)]
    elapsed = round(time.monotonic() - start, 3)
    result["summary"] = {"group": group, "issues": len(result["problems"]), "seconds": elapsed}
    with (folder / "report.json").open("x", encoding="utf8") as out:
        json.dump(result, out, indent=2, ensure_ascii=False)
    return 1 if result["problems"] else 0


def inspect_data(args, result, group):
    from wingcheck import CURRENT_PROFILE, CURRENT_OVERLAY, DEFAULT, Check, digest, local
    from package import release
    from story import Catalog, corpus, manuscript, scripts
    profile = local(args["profile"], CURRENT_PROFILE)
    game = local(args["game"], DEFAULT)
    overlay = local(args["overlay"], CURRENT_OVERLAY)
    pack = local(args["pck"], game / "Wingless.pck") if args["pck"] else None
    c = Check(game, profile, overlay, pack, set(args["scene"] or ()))
    result.update(problems=c.problems, counts=c.counts, profile=digest(profile),
                  game=str(game.relative_to(ROOT)), overlay=str(overlay.relative_to(ROOT)),
                  pack=str((pack or game / "Wingless.pck").relative_to(ROOT)))
    if group in ("all", "release"):
        release(c)
    if group in ("all", "corpus"):
        corpus(c)
    if group in ("all", "story", "routes", "stage"):
        catalog = Catalog()
        manuscript(c, catalog)
        scripts(c, catalog)
        if group in ("all", "routes"):
            from links import routes
            routes(c, catalog)
        if group in ("all", "stage"):
            from links import stage
            stage(c, catalog)
    if group == "selftest":
        from testing import exercise
        exercise(c, Path(sys.argv[1]))


if __name__ == "__main__":
    sys.exit(main())
