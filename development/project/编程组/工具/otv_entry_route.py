#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OTV source-backed entry route/state evaluator (public thin helper).

This module consumes already-parsed source scene metadata through the existing
`otv_scene_frontend.SceneBuilder` parser and the fixed 122 control/resource
shards. It does not parse the TaskDSL itself, does not implement a VM/scheduler,
and does not start the game.

The evaluator only interprets the source control/state task families needed for
entry/route initial-state proof:
  Tag, SceneJumpDialog(End), Jump_Tag, FlagOperation, FlagSwitch_Tag,
  GlobalFlagOperation, GlobalFlagSwitch_Tag, MessageSwitch_Tag, NextScene,
  End, Achievement.

Outputs are derived facts: task ids/types, opaque flag names/values, choice
targets, scene ids and state. Dialogue text/labels are never retained.
"""
from __future__ import annotations

import collections
import hashlib
import importlib.util
import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(r"E:\ZCode Workspace\Galgame")
G = ROOT / r"工程\我们没有翅膀——格雷塔迦露德与柳木原\编程组"
OTV = G / r"原作忠实层\OTV"
SRC = ROOT / r"临时\ISSUE-20261011-02\four-source-preservation-20261025-01\OTV-original"
PKG = Path(r"E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02\dispatch-20261103-thread120-entrywave\control-map")
SHARDS = PKG / r"package\otv_control_resource_map\shards"
AFTER = Path(r"E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02\dispatch-20261103-thread120-entrywave\readiness\current-readiness.json")
BEFORE = ROOT / r"子代理工作区\ISSUE-20261011-02\dispatch-20261103-apeiria-thread-120-current-readiness\decoupled-input-02\current-readiness.json"
IDX = OTV / "runtime_scene_index.json"
ADAPTER = OTV / "otv_entry_state_adapter.tjs"
FRONTEND = G / r"工具\otv_scene_frontend.py"

ROOTS = [
    ("S01_01", "natural", 0, 1),
    ("P01_01A", "alternate", 2, 2),
    ("P02_01A", "alternate", 3, 2),
    ("P03_01A", "alternate", 1, 2),
    ("P04_01A", "alternate", 4, 2),
]
ROOT_BY_INDEX = {0: "S01_01", 1: "P03_01A", 2: "P01_01A", 3: "P02_01A", 4: "P04_01A"}
SEAM_FROM = "S01_14J2"
SEAM_TO = "M01_01"

# Canonical classes for flags read by source gates (values above the highest
# tested threshold are equivalent for reachability).
CAP = {
    "ai_rt": 1, "asu_pts": 4, "hiy_pts": 4, "kyoutsu_rt": 1,
    "miy_pts": 2, "miya_clear": 1, "miya_flag": 1, "miya_h": 3,
    "miya_hflag": 1, "nar_pts": 2, "nar_sister": 1,
    "one_second": 1, "three_second": 1, "two_second": 1,
}
GCAP = {"one_clear": 1, "two_clear": 1, "three_clear": 1, "kobato_ed": 1}

STATE_PROPS = {
    "FlagName", "Action", "Operator", "Param", "AnswerMax",
    "AnswerMessageNumber0", "AnswerMessageNumber1", "AnswerMessageNumber2",
    "Message0Flag", "Message1Flag", "Message2Flag", "ID",
    "NextScene", "NextTag", "JumpNextTag", "Tasktype",
}
CONTROL_TYPES = {
    "Tag", "SceneJumpDialog", "SceneJumpDialogEnd", "Jump_Tag",
    "FlagOperation", "FlagSwitch_Tag", "GlobalFlagOperation",
    "GlobalFlagSwitch_Tag", "MessageSwitch_Tag", "NextScene", "End",
    "Achievement",
}


class StubAssets:
    """No payload access; the parser only needs the resource hook shapes."""
    def voice(self, *a, **k): return ""
    def texture(self, *a, **k): return ""
    def bgm(self, *a, **k): return ""
    def se(self, *a, **k): return ""
    def eyecatch(self, *a, **k): return ""
    def rule(self, *a, **k): return ""
    def character(self, *a, **k): return None
    def action(self, *a, **k): return {"frames": [], "total": 0, "loop": 0}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_json(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def load_frontend():
    spec = importlib.util.spec_from_file_location("otv_entry_route_front", str(FRONTEND))
    if spec is None or spec.loader is None:
        raise RuntimeError("E_FRONTEND_IMPORT")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_tables() -> Tuple[List[str], List[str]]:
    text = ADAPTER.read_text(encoding="utf-8")
    def arr(name):
        m = re.search(r'var %s = \[(.*?)\];' % name, text, re.S)
        if not m:
            raise RuntimeError("E_STATE_TABLE:" + name)
        return json.loads("[" + m.group(1) + "]")
    return arr("OTV_ES_SAVE_NAMES"), arr("OTV_ES_GLOBAL_NAMES")


SAVE_NAMES, GLOBAL_NAMES = load_tables()
SAVE_IDX = {n: i for i, n in enumerate(SAVE_NAMES)}
GLOBAL_SET = set(GLOBAL_NAMES)


def strip_quotes(s: Any) -> str:
    s = str(s or "").strip()
    if s.startswith('"'):
        s = s[1:]
    if s.endswith('"'):
        s = s[:-1]
    return s


def parse_action(raw: Any) -> Optional[Tuple[str, int]]:
    s = re.sub(r'[\s"]', '', str(raw or ""))
    if not s:
        return None
    op = s[0]
    if op not in "=+-":
        return None
    rhs = s[1:]
    if rhs.startswith(","):
        rhs = rhs[1:]
    if not re.fullmatch(r'-?\d+', rhs):
        return None
    return op, int(rhs)


def parse_choice(raw: Any) -> Tuple[str, str]:
    s = strip_quotes(raw)
    sep = s.find('","')
    if sep >= 0:
        return s[:sep], s[sep + 3:]
    q = re.findall(r'"([^"]*)"', s)
    if len(q) >= 2:
        return q[0], q[1]
    if len(q) == 1:
        return q[0], ""
    return "", ""


def parse_message_flag(raw: Any) -> Optional[Tuple[str, str, int]]:
    s = strip_quotes(raw)
    parts = [p.strip().strip('"') for p in s.split(",")]
    if len(parts) < 3:
        return None
    name, op, val = parts[0], parts[1], parts[2]
    if not name or op not in "=+-" or not re.fullmatch(r'-?\d+', val):
        return None
    return name, op, int(val)


def apply_save(save: List[int], name: str, op: str, val: int) -> Optional[str]:
    if name not in SAVE_IDX:
        return "unknown_save_flag:" + name
    i = SAVE_IDX[name]
    old = save[i]
    if op == "=":
        save[i] = val
    elif op == "+":
        save[i] = old + val
    elif op == "-":
        save[i] = old - val
    else:
        return "bad_flag_op:" + op
    return None


def eval_switch(name: str, op: str, param: int, save: List[int],
                glob: Dict[str, int], is_global: bool) -> Tuple[Optional[bool], Optional[str]]:
    if is_global:
        if name not in GLOBAL_SET:
            return None, "unknown_global_flag:" + name
        v = glob.get(name, 0)
        if op == "==":
            return v == param, None
        if op == "!=":
            return v != param, None
        return None, "bad_global_op:" + op
    if name not in SAVE_IDX:
        return None, "unknown_save_flag:" + name
    v = save[SAVE_IDX[name]]
    if op == "==":
        return v == param, None
    if op == "!=":
        return v != param, None
    if op == "<":
        return v < param, None
    if op == "<=":
        return v <= param, None
    if op == ">":
        return v > param, None
    if op == ">=":
        return v >= param, None
    return None, "bad_save_op:" + op


def component_of(scene: str) -> int:
    s = str(scene)
    if s.startswith("M"):
        return 0
    if s.startswith("S"):
        return 5
    if s.startswith("P0") and len(s) >= 3 and s[2] in "1234":
        return int(s[2])
    return -1


def parse_scene(front, sid: str, scene_ids: set) -> Dict[str, Any]:
    builder = front.SceneBuilder(StubAssets(), {}, {}, str(SRC / sid), "", scene_ids)
    scene = builder.build()
    tasks = {}
    for t in scene["tasks"]:
        if t["task_type"] not in CONTROL_TYPES:
            continue
        props = {p["k"]: p["v"] for p in t["props"] if p["k"] in STATE_PROPS}
        tasks[str(t["id"])] = {
            "id": t["id"], "type": t["task_type"],
            "next_tag": t["next_tag"], "jump_tag": t["jump_tag"],
            "next_scene": t["next_scene"], "props": props,
        }
    labels = {row["name"]: row["id"] for row in scene["labels"]}
    return {
        "id": sid,
        "run_task_ids": scene["run_task_ids"],
        "labels": labels,
        "tasks": tasks,
        "task_types": scene["task_types"],
    }


def parse_shard_edges(sid: str) -> List[Dict[str, Any]]:
    p = SHARDS / (sid + ".tjs")
    s = p.read_text(encoding="utf-8", errors="replace")
    i = s.find("control_edges: [")
    j = s.find("], resource_bindings:")
    if i < 0 or j < 0:
        raise RuntimeError("E_SHARD_SECTION:" + sid)
    i += len("control_edges: [")
    kv = re.compile(r'([A-Za-z_][A-Za-z0-9_]*):\s*("(?:[^"\\]|\\.)*"|[^,\]]+)')
    out = []
    for m in re.finditer(r'%\[(.*?)\]', s[i:j], re.S):
        row = {}
        for k, v in kv.findall(m.group(1)):
            v = v.strip()
            if v.startswith('"') and v.endswith('"'):
                v = v[1:-1]
            elif v == "true":
                v = True
            elif v == "false":
                v = False
            elif re.fullmatch(r'-?\d+', v):
                v = int(v)
            row[k] = v
        out.append(row)
    return out


def build_model(scene_ids: Optional[set] = None) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    idx = json.load(open(IDX, encoding="utf-8"))
    scene_ids = scene_ids or {s["id"] for s in idx["scenes"]}
    front = load_frontend()
    model = {}
    for sid in sorted(scene_ids):
        model[sid] = parse_scene(front, sid, scene_ids)
    edges = {sid: parse_shard_edges(sid) for sid in sorted(scene_ids)}
    return model, edges


def canon_save(save: List[int]) -> Tuple[int, ...]:
    out = []
    for i, n in enumerate(SAVE_NAMES):
        out.append(min(save[i], CAP[n]) if n in CAP else 0)
    return tuple(out)


def canon_global(glob: Dict[str, int]) -> Tuple[Tuple[str, int], ...]:
    return tuple(sorted((k, min(v, GCAP[k])) for k, v in glob.items() if k in GCAP))


def canon_key(scene: str, save: List[int], glob: Dict[str, int]) -> Tuple[Any, ...]:
    return scene, canon_save(save), canon_global(glob)


def run_scene(model: Dict[str, Any], edges: Dict[str, Any], sid: str,
              save: List[int], glob: Dict[str, int], ach: List[int],
              msg: Dict[str, str], expand: bool = False,
              fixed_choices: Optional[Dict[Tuple[str, int], int]] = None):
    """Execute one scene's source control/state tasks.

    Returns (outcomes, blockers). Each outcome is a dict with next/save/global/
    achievements/message_done/steps/choices. Branching is exhaustive when
    fixed_choices is None; otherwise the mapping must cover each choice met.
    """
    sm = model[sid]
    run = list(sm["run_task_ids"])
    if expand:
        extra = [int(tid) for tid in sm["tasks"] if int(tid) not in set(run)]
        if extra:
            run += sorted(extra)
    by = sm["tasks"]
    labels = sm["labels"]
    outcomes: List[Dict[str, Any]] = []
    blockers: List[Tuple[str, Dict[str, Any]]] = []
    guard = [0]

    def walk(idx: int, save: List[int], glob: Dict[str, int], ach: List[int],
             msg: Dict[str, str], steps: List[Dict[str, Any]],
             choices: Dict[Tuple[str, int], int]):
        while idx < len(run):
            guard[0] += 1
            if guard[0] > 5000:
                blockers.append(("scene_loop_guard", {"scene": sid}))
                return
            tid = run[idx]
            t = by.get(str(tid))
            if not t:
                idx += 1
                continue
            ty = t["type"]
            pr = t["props"]
            if ty in ("Tag", "SceneJumpDialogEnd"):
                idx += 1
                continue
            if ty == "SceneJumpDialog":
                # Canonical route: the player/test drive chooses NoJump.
                target = t["next_tag"]
                steps.append({"kind": "dialog", "scene": sid, "task": tid, "action": "nojump"})
                if not target:
                    idx += 1
                    continue
                if target not in labels:
                    blockers.append(("dialog_target_missing", {"scene": sid, "task": tid, "target": target}))
                    return
                tgt = labels[target]
                if tgt not in run:
                    blockers.append(("dialog_target_not_in_run", {"scene": sid, "task": tid, "target": target}))
                    return
                idx = run.index(tgt)
                continue
            if ty == "Jump_Tag":
                target = t["next_tag"]
                steps.append({"kind": "jump_tag", "scene": sid, "task": tid, "target": target})
                if not target:
                    blockers.append(("jump_target_empty", {"scene": sid, "task": tid}))
                    return
                if target not in labels:
                    blockers.append(("jump_target_missing", {"scene": sid, "task": tid, "target": target}))
                    return
                tgt = labels[target]
                if tgt not in run:
                    blockers.append(("jump_target_not_in_run", {"scene": sid, "task": tid, "target": target}))
                    return
                idx = run.index(tgt)
                continue
            if ty == "FlagOperation":
                name = strip_quotes(pr.get("FlagName", ""))
                act = parse_action(pr.get("Action", ""))
                if not act:
                    blockers.append(("flag_action_unknown", {"scene": sid, "task": tid}))
                    return
                err = apply_save(save, name, act[0], act[1])
                if err:
                    blockers.append((err, {"scene": sid, "task": tid}))
                    return
                steps.append({"kind": "save_flag", "scene": sid, "task": tid,
                              "name": name, "op": act[0], "value": act[1]})
                idx += 1
                continue
            if ty == "FlagSwitch_Tag":
                name = strip_quotes(pr.get("FlagName", ""))
                op = strip_quotes(pr.get("Operator", ""))
                raw = strip_quotes(pr.get("Param", ""))
                if not re.fullmatch(r'-?\d+', raw):
                    blockers.append(("flag_switch_param", {"scene": sid, "task": tid}))
                    return
                ok, err = eval_switch(name, op, int(raw), save, glob, False)
                if err:
                    blockers.append((err, {"scene": sid, "task": tid}))
                    return
                steps.append({"kind": "save_switch", "scene": sid, "task": tid,
                              "name": name, "op": op, "param": int(raw),
                              "result": 1 if ok else 0})
                if ok:
                    target = t["next_tag"]
                    if not target:
                        blockers.append(("switch_target_empty", {"scene": sid, "task": tid}))
                        return
                    if target not in labels:
                        blockers.append(("switch_target_missing", {"scene": sid, "task": tid, "target": target}))
                        return
                    tgt = labels[target]
                    if tgt not in run:
                        blockers.append(("switch_target_not_in_run", {"scene": sid, "task": tid, "target": target}))
                        return
                    idx = run.index(tgt)
                    continue
                idx += 1
                continue
            if ty == "GlobalFlagOperation":
                name = strip_quotes(pr.get("FlagName", ""))
                act = parse_action(pr.get("Action", ""))
                if not act:
                    blockers.append(("global_flag_action_unknown", {"scene": sid, "task": tid}))
                    return
                if name not in GLOBAL_SET:
                    blockers.append(("unknown_global_flag:" + name, {"scene": sid, "task": tid}))
                    return
                if act[0] != "=":
                    blockers.append(("global_flag_op_unsupported", {"scene": sid, "task": tid}))
                    return
                glob[name] = act[1]
                steps.append({"kind": "global_flag", "scene": sid, "task": tid,
                              "name": name, "value": act[1]})
                idx += 1
                continue
            if ty == "GlobalFlagSwitch_Tag":
                name = strip_quotes(pr.get("FlagName", ""))
                op = strip_quotes(pr.get("Operator", ""))
                raw = strip_quotes(pr.get("Param", ""))
                if not re.fullmatch(r'-?\d+', raw):
                    blockers.append(("global_switch_param", {"scene": sid, "task": tid}))
                    return
                ok, err = eval_switch(name, op, int(raw), save, glob, True)
                if err:
                    blockers.append((err, {"scene": sid, "task": tid}))
                    return
                steps.append({"kind": "global_switch", "scene": sid, "task": tid,
                              "name": name, "op": op, "param": int(raw),
                              "result": 1 if ok else 0})
                if ok:
                    target = t["next_tag"]
                    if not target:
                        blockers.append(("global_switch_target_empty", {"scene": sid, "task": tid}))
                        return
                    if target not in labels:
                        blockers.append(("global_switch_target_missing", {"scene": sid, "task": tid, "target": target}))
                        return
                    tgt = labels[target]
                    if tgt not in run:
                        blockers.append(("global_switch_target_not_in_run", {"scene": sid, "task": tid, "target": target}))
                        return
                    idx = run.index(tgt)
                    continue
                idx += 1
                continue
            if ty == "MessageSwitch_Tag":
                n = int(strip_quotes(pr.get("AnswerMax", "-1")) or -1)
                if n < 2 or n > 3:
                    blockers.append(("choice_count", {"scene": sid, "task": tid, "count": n}))
                    return
                if fixed_choices is not None:
                    c = fixed_choices.get((sid, tid))
                    if c is None:
                        blockers.append(("choice_not_planned", {"scene": sid, "task": tid}))
                        return
                    opts = [c]
                else:
                    opts = list(range(n))
                for c in opts:
                    if c < 0 or c >= n:
                        blockers.append(("choice_index", {"scene": sid, "task": tid, "choice": c}))
                        continue
                    tag, _label = parse_choice(pr.get("AnswerMessageNumber%d" % c, ""))
                    mf = parse_message_flag(pr.get("Message%dFlag" % c, ""))
                    if not tag:
                        blockers.append(("choice_target_empty", {"scene": sid, "task": tid, "choice": c}))
                        continue
                    if tag not in labels:
                        blockers.append(("choice_target_missing", {"scene": sid, "task": tid,
                                                                   "choice": c, "tag": tag}))
                        continue
                    tgt = labels[tag]
                    if tgt not in run:
                        blockers.append(("choice_target_not_in_run", {"scene": sid, "task": tid,
                                                                      "choice": c, "tag": tag}))
                        continue
                    nsave = list(save)
                    nglob = dict(glob)
                    nach = list(ach)
                    nmsg = dict(msg)
                    if mf:
                        err = apply_save(nsave, mf[0], mf[1], mf[2])
                        if err:
                            blockers.append((err, {"scene": sid, "task": tid, "choice": c}))
                            continue
                    nmsg[sid + ":" + str(tid) + ":" + str(c)] = tag
                    nsteps = steps + [{"kind": "choice", "scene": sid, "task": tid,
                                       "choice": c, "tag": tag,
                                       "flag": ({"name": mf[0], "op": mf[1], "value": mf[2]} if mf else None)}]
                    nchoices = dict(choices)
                    nchoices[(sid, tid)] = c
                    walk(run.index(tgt), nsave, nglob, nach, nmsg, nsteps, nchoices)
                return
            if ty == "Achievement":
                raw = strip_quotes(pr.get("ID", ""))
                if not re.fullmatch(r'\d+', raw):
                    blockers.append(("achievement_id", {"scene": sid, "task": tid}))
                    return
                if int(raw) not in ach:
                    ach.append(int(raw))
                steps.append({"kind": "achievement", "scene": sid, "task": tid, "id": int(raw)})
                idx += 1
                continue
            if ty == "NextScene":
                edge = None
                for e in edges.get(sid, []):
                    if e.get("kind") == "next_scene" and int(e.get("source_task_id", -1)) == tid:
                        edge = e
                        break
                if edge is not None:
                    if not edge.get("target_resolved"):
                        blockers.append(("unresolved_next_scene", {
                            "scene": sid, "task": tid,
                            "target_sha256": edge.get("target_value_sha256"),
                            "target_len": edge.get("target_value_length")}))
                        return
                    target = edge["target_scene"]
                else:
                    target = t["next_scene"]
                if not target:
                    blockers.append(("next_scene_empty", {"scene": sid, "task": tid}))
                    return
                if target not in model:
                    blockers.append(("next_scene_not_indexed", {"scene": sid, "task": tid, "target": target}))
                    return
                outcomes.append({
                    "next": target, "save": list(save), "global": dict(glob),
                    "achievements": list(ach), "message_done": dict(msg),
                    "steps": steps + [{"kind": "next_scene", "scene": sid, "task": tid, "target": target}],
                    "choices": dict(choices),
                })
                return
            if ty == "End":
                outcomes.append({
                    "next": None, "save": list(save), "global": dict(glob),
                    "achievements": list(ach), "message_done": dict(msg),
                    "steps": steps + [{"kind": "end", "scene": sid, "task": tid}],
                    "choices": dict(choices),
                })
                return
            idx += 1
        blockers.append(("run_end_without_transition", {"scene": sid,
                                                        "last_task": run[-1] if run else None}))

    walk(0, list(save), dict(glob), list(ach), dict(msg), [], {})
    return outcomes, blockers


def bfs(model: Dict[str, Any], edges: Dict[str, Any], init_globals: Dict[str, int],
        expand: bool, cap: int = 250000) -> Dict[str, Any]:
    start = [0] * len(SAVE_NAMES)
    queue = collections.deque()
    for root, mode, start_index, proof in ROOTS:
        queue.append((root, list(start), dict(init_globals), [], {}, (),
                      mode, start_index, proof))
    seen = set()
    reached: Dict[str, Any] = {}
    blocked: Dict[str, List[Dict[str, Any]]] = collections.defaultdict(list)
    explored = 0
    while queue:
        sid, save, glob, ach, msg, path, mode, start_index, proof = queue.popleft()
        explored += 1
        if explored > cap:
            raise RuntimeError("E_BFS_CAP:%d" % cap)
        key = canon_key(sid, save, glob)
        if key in seen:
            continue
        seen.add(key)
        if sid not in reached:
            reached[sid] = {"scene": sid, "mode": mode, "start_index": start_index,
                            "proof": proof, "path": path}
        outcomes, blockers = run_scene(model, edges, sid, save, glob, ach, msg,
                                       expand=expand)
        if not outcomes:
            for reason, detail in blockers[:6]:
                blocked[sid].append({"reason": reason, "detail": detail, "mode": mode})
            continue
        for out in outcomes:
            nxt = out["next"]
            if nxt is None:
                continue
            choice_steps = tuple((s["scene"], s["task"], s["choice"])
                                 for s in out["steps"] if s["kind"] == "choice")
            queue.append((nxt, out["save"], out["global"], out["achievements"],
                          out["message_done"], path + choice_steps,
                          mode, start_index, proof))
    return {"reached": reached, "blocked": dict(blocked),
            "explored": explored, "seen": len(seen),
            "init_globals": dict(init_globals), "expand": expand}


def replay(model: Dict[str, Any], edges: Dict[str, Any], root: str,
           path_choices: List[Tuple[str, int, int]], init_globals: Dict[str, int],
           expand: bool, target: str) -> Dict[str, Any]:
    """Replay a choice path and return the exact state at target scene entry."""
    choice_map = {(s, t): c for s, t, c in path_choices}
    save = [0] * len(SAVE_NAMES)
    glob = dict(init_globals)
    ach: List[int] = []
    msg: Dict[str, str] = {}
    sid = root
    route = [root]
    steps_all: List[Dict[str, Any]] = []
    if sid == target:
        return {"ok": True, "route": route, "save": save, "global": glob,
                "achievements": ach, "message_done": msg, "steps": steps_all}
    for _ in range(600):
        outcomes, blockers = run_scene(model, edges, sid, save, glob, ach, msg,
                                       expand=expand, fixed_choices=choice_map)
        if not outcomes:
            return {"ok": False, "route": route, "blockers": blockers[:6]}
        out = outcomes[0]
        save, glob = out["save"], out["global"]
        ach, msg = out["achievements"], out["message_done"]
        steps_all.extend(out["steps"])
        nxt = out["next"]
        if nxt is None:
            return {"ok": False, "route": route, "blockers": [("end_before_target", {"scene": sid})]}
        route.append(nxt)
        sid = nxt
        if sid == target:
            return {"ok": True, "route": route, "save": save, "global": glob,
                    "achievements": ach, "message_done": msg, "steps": steps_all}
    return {"ok": False, "route": route, "blockers": [("replay_guard", {"scene": sid})]}


def state_snapshot(save: List[int], glob: Dict[str, int],
                   ach: List[int], msg: Dict[str, str]) -> Dict[str, Any]:
    return {
        "save": list(save),
        "global_set": {k: v for k, v in sorted(glob.items())},
        "achievements": sorted(ach),
        "message_done": [{"key": k, "target": v} for k, v in sorted(msg.items())],
    }


def checkpoint_for(scene: str, mode: str, start_index: int, proof: int,
                   save: List[int], glob: Dict[str, int], ach: List[int],
                   msg: Dict[str, str]) -> Dict[str, Any]:
    comp = component_of(scene)
    from_scene = ""
    carry = 0
    if comp == 0:
        from_scene = SEAM_FROM
        carry = 1
    return {
        "schema": "otv-story-route-checkpoint/1",
        "boundary": "scene_entry",
        "task_index": 0,
        "scene": scene,
        "mode": mode,
        "component": comp,
        "start_index": start_index,
        "proof": proof,
        "reset_save": 1,
        "reset_global": 0,
        "carry": carry,
        "from": from_scene,
        "save": list(save),
        "story": {
            "schema": "otv-global-story-state/1",
            "flags": [{"name": k, "value": v} for k, v in sorted(glob.items())],
            "achievements": sorted(ach),
        },
        "backlog": {"schema": "otv-backlog-state/1", "entries": []},
        "message_done": [{"key": k, "target": v} for k, v in sorted(msg.items())],
    }


def checkpoint_compatible(scene: str, mode: str, proof: int) -> Tuple[bool, str]:
    comp = component_of(scene)
    if comp < 0:
        return False, "unknown_component"
    if mode == "natural":
        if comp == 5:
            return True, ""
        if comp == 0:
            # M01_01 is the seam entry; M01_02..M09_02 are the same component 0
            # continuation with from=S01_14J2 and carry=1. The public
            # OtvEntryStateCheckpointValidate accepts this exact shape.
            return True, ""
        return False, "validator_natural_component"
    if mode == "alternate":
        if comp in (1, 2, 3, 4):
            return True, ""
        return False, "validator_alternate_component"
    return False, "validator_mode"


def choice_list(path_choices: List[Tuple[str, int, int]]) -> List[Dict[str, Any]]:
    out = []
    for scene, task, choice in path_choices:
        out.append({"scene": scene, "task": int(task), "choice": int(choice)})
    return out
