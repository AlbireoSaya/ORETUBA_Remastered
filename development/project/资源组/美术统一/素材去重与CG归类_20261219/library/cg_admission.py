"""Bind the trial's CG-only admission independently of the remaining scenery inspections."""
from __future__ import annotations

import argparse
from collections import Counter

from gallery import HERE, Q, TEMP, check, compact, digest, parse, rel, sha
from sources import records, unique


PHASE = TEMP / "phase01"
PHASE_PIN = "8c91c107fd4d4287c3198a05986dab52428187d3341ee9f2514a8e457c1799b3"
ENTRIES_PIN = "fd8050e38a69d59d75536eb850125086edae8531fc8561d07671d021113499ae"
SIGNED = Q / "visual/r01/visual.jsonl"
SIGNED_PIN = "cad03780bd18796edf7e20d84836e2ef2893045e174d9fd08fe1863026cd7237"
ADMITTED_PIN = "cfee0ce3d25fd08371147dd4274ac17812e016bd35e752471428e5f9cd833b7a"
ADMITTED = HERE / "cg-admission.jsonl"
PROOF = HERE / "cg-admission.json"
FIELDS = ("key", "path", "sha256", "bytes", "width", "height", "selected_source", "selected_source_key",
          "kind", "age_gate", "selected_gate", "visual_age_gate", "gates", "visits", "review", "preview_ok")


def project(rows, visual):
    result = {}
    for row in rows:
        k = row["key"]
        if not k.startswith(("h:", "a:")) or row["kind"] != "cg" or row["preview_ok"] is not True:
            continue
        evidence = visual[k]
        check(k not in result and row["review"] is False and not row["conflicts"] and not row["pending"],
              ("CG veto", k))
        check(evidence.get("preview_ok") is True and evidence["review"] is False and
              all(row[f] == evidence[f] for f in ("path", "key", "sha256", "kind"))
              and row["visual_age_gate"] == evidence["age_gate"] == "all_ages"
              and "restricted" not in (row["age_gate"], row["selected_gate"]), ("CG evidence", k))
        result[k] = {name: row[name] for name in FIELDS}
    check(Counter(k[0] for k in result) == {"h": 253, "a": 1}, "changed CG admission keys")
    check(len({r["sha256"] for r in result.values()}) == 242, "changed CG object count")
    return b"".join((compact(result[k]) + "\n").encode() for k in sorted(result))


def receipt(data):
    return (compact({"schema": "wingless-trial-cg-admission/1", "task": "WINGS-ART-01/library",
                     "scope": "only explicitly approved h:/a: CGs, before the trial's own eligibility checks",
                     "phase_manifest_sha256": PHASE_PIN, "phase_entries_sha256": ENTRIES_PIN,
                     "visual": rel(SIGNED), "visual_sha256": SIGNED_PIN, "sha256": sha(data),
                     "file": ADMITTED.name, "keys": 254, "hd": 253, "current": 1, "objects": 242}) + "\n").encode()


def compare(rows, visual):
    current = project((row for row in rows if not row["trial_excluded"]), visual)
    check(sha(current) == ADMITTED_PIN and current == ADMITTED.read_bytes() and receipt(current) == PROOF.read_bytes()
          and digest(SIGNED) == SIGNED_PIN, "CG admission changed")
    admitted = unique(ADMITTED)
    excluded = []
    for row in rows:
        key = row["key"]
        check(row["trial_cg_admitted"] is (key in admitted), ("trial acceptance mismatch", key))
        if row["trial_excluded"]:
            check(key not in admitted and row["kind"] in ("cg", "background")
                  and visual[key].get("trial_excluded") is True, ("unproved trial exclusion", key))
            excluded.append(key)
    return {"keys": 254, "objects": 242, "same_as_phase01": True, "sha256": sha(current),
            "explicitly_excluded_keys": excluded}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    check(digest(SIGNED) == SIGNED_PIN, "visual release changed")
    if args.write:
        check(digest(PHASE / "manifest.json") == PHASE_PIN and digest(PHASE / "entries.jsonl") == ENTRIES_PIN,
              "trial intake changed")
        proof = parse((PHASE / "manifest.json").read_bytes())
        check(proof["outputs"]["entries.jsonl"] == ENTRIES_PIN
              and proof["inputs"][rel(Q / "visual/visual.jsonl")] == SIGNED_PIN, "trial pins")
        admitted = project((r for _, r in records(PHASE / "entries.jsonl")), unique(SIGNED))
        for p, body in ((ADMITTED, admitted), (PROOF, receipt(admitted))):
            check(p.resolve() == p and p.parent == HERE, p)
            if p.exists():
                check(p.read_bytes() == body, ("frozen CG file differs", p))
            else:
                with p.open("xb") as out:
                    out.write(body)
    data = ADMITTED.read_bytes()
    check(sha(data) == ADMITTED_PIN and receipt(data) == PROOF.read_bytes(), "CG proof does not match")
    original = unique(SIGNED)
    accepted = unique(ADMITTED)
    check(accepted.keys() == {k for k, r in original.items() if k.startswith(("a:", "h:"))
                              and r["kind"] == "cg" and r.get("preview_ok") is True}, "approval key drift")
    for k, row in accepted.items():
        check(row["preview_ok"] is True and not row["review"] and
              all(row[f] == original[k][f] for f in ("key", "sha256", "path", "kind")), k)
    print(PROOF.read_text(encoding="utf-8").strip())


if __name__ == "__main__":
    main()
