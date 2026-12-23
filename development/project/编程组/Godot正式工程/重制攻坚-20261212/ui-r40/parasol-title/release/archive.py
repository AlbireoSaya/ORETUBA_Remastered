"""Read-only check of a frozen candidate, independent of the current project overlay."""
import argparse
import json

from build import inspect_all
from parasol_release import (BASE, DOC, DOC_BASE, candidate, pk, plain, read, source, v)


def archived(label, approved_sha, approved_doc):
    path, pin = candidate(label)
    assert pin == approved_sha
    folder = path.parent
    delta = read(folder / "delta.json")
    assert delta["doc_base"] == DOC_BASE and delta["base"] == BASE
    assert delta["doc"] == approved_doc == v.digest(plain(folder / DOC))
    raw, before = source()
    data = path.read_bytes()
    members = pk.parse(data)
    assert pk.encode(raw, members) == data and v.sha(data) == pin
    inventory, proof = inspect_all(path, data, members)
    assert inventory == read(folder / "inventory.json")
    assert all(delta[k] == value for k, value in proof.items())
    assert delta["items"] == len(members) and not delta["removed"]
    assert before.keys() <= members.keys()
    added = {k: {"after": v.sha(chunk), "size": len(chunk)}
             for k, chunk in members.items() if k not in before}
    changed = {k: {"before": v.sha(before[k]), "after": v.sha(chunk),
                   "previous": len(before[k]), "size": len(chunk)}
               for k, chunk in members.items() if k in before and before[k] != chunk}
    assert delta["added"] == added and delta["changed"] == changed
    assert delta["unchanged"] == len(before) - len(changed)
    assert delta["overlay"] == {k: row["after"] for k, row in (added | changed).items()}
    assert set(changed) == {"formal/ui/title_panel.gd", "formal/ui/title_menu.gd", "formal/ui/interface_audio.gd"}
    assert all(k == "formal/ui/parasol_audio.gd" or k.startswith("r40/parasol/") for k in added)
    return {"label": label, "pck": pin, "doc": approved_doc, "members": len(members),
            "unchanged": delta["unchanged"], "added": len(added), "changed": len(changed),
            "inventory": v.digest(folder / "inventory.json"), "delta": v.digest(folder / "delta.json")}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label")
    cli.add_argument("sha", type=str.lower)
    cli.add_argument("doc", type=str.lower)
    opts = cli.parse_args()
    print(json.dumps(archived(opts.label, opts.sha, opts.doc), ensure_ascii=False, indent=2))

