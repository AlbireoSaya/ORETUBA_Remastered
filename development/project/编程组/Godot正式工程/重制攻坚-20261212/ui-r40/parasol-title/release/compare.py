"""Verify and record the expected member delta across two archived PCKs."""
import argparse
from parasol_release import DOC, candidate, pk, v


def compare(previous, label, names):
    assert label != previous
    old, old_pin = candidate(previous)
    new, pin = candidate(label)
    before, after = pk.parse(old.read_bytes()), pk.parse(new.read_bytes())
    assert before.keys() == after.keys() and old_pin != pin
    changed = {k: {"before": v.sha(before[k]), "after": v.sha(b)}
               for k, b in after.items() if b != before[k]}
    assert set(changed) == set(names), (names, changed.keys())
    assert (old.parent / DOC).read_bytes() == (new.parent / DOC).read_bytes()
    assert v.digest(old) == old_pin and v.digest(new) == pin
    report = {"before": old_pin, "after": pin, "changed": changed, "unchanged": len(after) - len(changed),
              "doc": v.digest(new.parent / DOC)}
    v.emit(new.parent / ("from-" + previous + ".json"), report)
    print(previous, label, sorted(changed), report["unchanged"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("previous")
    cli.add_argument("label")
    cli.add_argument("names", nargs="+")
    opt = cli.parse_args()
    compare(opt.previous, opt.label, opt.names)

