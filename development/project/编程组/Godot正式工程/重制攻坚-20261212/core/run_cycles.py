"""Run the same isolated startup or direct-mount test on either A1 base or joint sources."""
from pathlib import Path
import argparse, os, sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/"release"))
import light

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("sources", choices=["base", "joint"])
    ap.add_argument("entry", choices=["direct", "startup"])
    args = ap.parse_args()
    os.environ["A1_ENTRY"] = args.entry
    os.environ.pop("A1_CYCLE", None)
    # Preserve the shared command, hidden headless launch, profile isolation, and lifecycle.
    execute = light.execute
    def verbose(engine, folder, env, label, switches, timeout):
        return execute(engine, folder, env, label, ["--verbose", *switches], timeout)
    light.execute = verbose
    selection = ["--base-only"] if args.sources == "base" else ["--with", "perf", "runtime", "system", "finale", "flow", "script"]
    sys.argv = [str(HERE.parent/"release/light.py"), "core", *selection, "--script", str(HERE/"cycle_probe.gd")]
    light.main()

if __name__=="__main__":
    main()
