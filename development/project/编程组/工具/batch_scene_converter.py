#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""H33W supported-source batch selector/graph/coverage. No source text emitted."""
import argparse, hashlib, json, os, re, sys


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", required=True)
    ap.add_argument("--source-root", required=True)
    ap.add_argument("--converted", required=True)
    ap.add_argument("--graph", required=True)
    ap.add_argument("--coverage", required=True)
    ap.add_argument("--bundle", default="")
    ap.add_argument("--build-summary", default="")
    ap.add_argument("--all-scenes", action="store_true")
    a = ap.parse_args()
    idx = json.load(open(a.index, encoding="utf-8"))
    scenes = idx.get("scenes", [])
    selected = list(scenes) if a.all_scenes else [s for s in scenes if s.get("status") == "resource_ready"]
    excluded = [s for s in scenes if s.get("status") != "resource_ready"]
    os.makedirs(a.converted, exist_ok=True)
    sources = []
    for s in selected:
        p = os.path.join(a.source_root, s["id"])
        if not os.path.isfile(p):
            raise SystemExit("E_SOURCE_MISSING " + s["id"])
        sources.append(p)
    json.dump({"scenes": [s["id"] for s in selected], "sources": sources},
              open(os.path.join(a.converted, "scene_sources.json"), "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=2)
    graph = {
        "schema": "otv-supported-scene-graph/1",
        "source": os.path.abspath(a.source_root),
        "index_generated_at": idx.get("generated_at"),
        "selected_count": len(selected), "excluded_count": len(excluded),
        "nodes": [{"id": s["id"], "sha256": s["sha256"], "bytes": s.get("bytes", 0),
                   "tasks": s.get("tasks", 0), "run": s.get("run", 0), "exec": s.get("exec", 0),
                   "resource_status": s.get("status"), "refs": s.get("refs", 0),
                   "available": s.get("available", 0), "missing": s.get("missing", 0),
                   "unsupported": s.get("unsupported", 0), "semantic": s.get("semantic", 0),
                   "selected": (a.all_scenes or s.get("status") == "resource_ready")}
                  for s in scenes],
        "edges": [],
    }
    coverage = {
        "schema": "otv-supported-source-coverage/1",
        "index": os.path.abspath(a.index),
        "source_root": os.path.abspath(a.source_root),
        "structure": {"source_files_present": idx.get("summary", {}).get("source_files_present"),
                      "scene_sources": len(scenes), "selected": len(selected),
                      "excluded": len(excluded), "data_sources": idx.get("summary", {}).get("data_sources")},
        "selection": {"rule": "all parsed source scenes (static batch; readiness tracked in resource_summary)" if a.all_scenes else "resource_index.scenes.status == resource_ready",
                      "selected": [s["id"] for s in selected],
                      "excluded": [{"id": s["id"], "status": s.get("status"),
                                    "missing": s.get("missing", 0), "unsupported": s.get("unsupported", 0),
                                    "semantic": s.get("semantic", 0)} for s in excluded]},
        "resource_summary": {"by_kind": idx.get("summary", {}).get("by_kind"),
                             "by_status": idx.get("summary", {}).get("by_status"),
                             "extracted_files": idx.get("summary", {}).get("extracted_files"),
                             "extracted_bytes": idx.get("summary", {}).get("extracted_bytes")},
        "unsupported_families": [x for x in idx.get("non_file", [])
                                 if x.get("status") in ("semantic_33", "unsupported_frontend")],
        "task_types": {},
        "scene_graph_edges": 0,
        "normal_entry": "M01_01",
        "note": "static selected bundle; actual run scope is recorded separately",
    }
    if a.bundle and os.path.isfile(a.bundle):
        btxt = open(a.bundle, encoding="utf-8").read()
        starts = [(m.start(), m.group(1)) for m in re.finditer(r'id: "(M0\d_\d\d|S0\d_[^"]+|P0\d_[^"]+)"', btxt)]
        # bundle scene ids are quoted in scene records; use selected IDs to avoid dialogue/SceneName extraction
        pos_by_id = {}
        for sid in [s["id"] for s in selected]:
            m = re.search(r'id: "%s"' % re.escape(sid), btxt)
            if m: pos_by_id[sid] = m.start()
        ordered = sorted(pos_by_id.items(), key=lambda kv: kv[1])
        for i, (sid, pos) in enumerate(ordered):
            end = ordered[i + 1][1] if i + 1 < len(ordered) else len(btxt)
            block = btxt[pos:end]
            nexts = []
            for t in re.finditer(r'task_type: "(NextScene|SceneJump)",[^\n]*', block):
                m = re.search(r'next_scene: "([^"]*)"', t.group(0))
                if m and m.group(1): nexts.append(m.group(1))
            uniq = []
            for x in nexts:
                if x not in uniq: uniq.append(x)
            for n in uniq:
                graph["edges"].append({"from": sid, "to": n,
                                       "supported": any(s["id"] == n for s in selected)})
            for ty in re.findall(r'task_type: "([^"]+)"', block):
                coverage["task_types"][ty] = coverage["task_types"].get(ty, 0) + 1
        coverage["scene_graph_edges"] = len(graph["edges"])
    if a.build_summary and os.path.isfile(a.build_summary):
        bs = json.load(open(a.build_summary, encoding="utf-8"))
        coverage["build"] = {"scenes": len(bs.get("scenes", [])),
                             "totals": bs.get("totals"),
                             "resources": len(bs.get("resources", [])) if isinstance(bs.get("resources"), list) else bs.get("resources"),
                             "missing": len(bs.get("missing", [])),
                             "missing_kinds": (lambda ms: {k: sum(1 for m in ms if m.get("kind") == k) for k in sorted({m.get("kind") for m in ms})})(bs.get("missing", [])),
                             "allow_missing": True}
    json.dump(graph, open(a.graph, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=2)
    json.dump(coverage, open(a.coverage, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=2)
    print("[batch] selected=%d excluded=%d edges=%d" % (len(selected), len(excluded), len(graph["edges"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
