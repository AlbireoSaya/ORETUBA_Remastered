"""Isolated packaging, source drift and interruption tests. No engine or installed-file writes."""
from contextlib import ExitStack
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace
import argparse
import json
import os
import tempfile

import foundation as f
import assembly as a
import baseline as b
import motion_pack as m
import publication as p

PACK, DOC = f.PACK, f.DOC
SIDE = "WinglessMotion.assets"
GUIDE = "r02:54ad8e0c054ac232bbdf74dfef249e6a631ada4c45410c823cf086b52a37e943"
tests = []


def passed(name, condition=True):
    f.require(condition, "failed test: "+name)
    tests.append(name)


def deny(name, call):
    try:
        call()
    except (AssertionError, OSError, ValueError):
        tests.append(name)
        return
    raise AssertionError("unexpected acceptance: "+name)


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    f.emit(path, data)


def fixture(stack, root):
    i = f.subdirectory(root, "tmp")
    folder = f.subdirectory(root, "modules")
    out = f.subdirectory(i, "release")
    for module in (f,m,a,p):
        stack.enter_context(patch.object(module, "RUNS", out))
    stack.enter_context(patch.object(f, "F", folder))
    for module in (f,m,a):
        stack.enter_context(patch.object(module, "I", i))
    inputs = {}
    for name in f.MODULES:
        keys = [f"motion/{name}.gd"]
        if name == "bridge":
            keys.append("formal/player.gd")
        if name == "options":
            keys = ["system/settings.gd"]
        if name == "performance":
            keys = ["formal/session.gd"]
        if name == "title":
            keys += ["motion/title/eye.gdshader","routes/eyes/skin.gdshaderinc"]
        if name == "voice":
            keys += ["motion/voice/curves.bin"]
        for k in keys:
            src = b"extends Node\n# isolated test only\n"
            if k.endswith(".gdshader"):
                src = b'#include "res://routes/eyes/skin.gdshaderinc"\n'
            elif k.endswith(".gdshaderinc"):
                src = b"// local fixture\n"
            elif k.endswith(".bin"):
                src = bytes(range(256))
            elif k in ("formal/session.gd", "formal/player.gd", "system/settings.gd"):
                src = (f.BASE/"project"/k).read_bytes() + b"\n# isolated test only\n"
            put(folder/name/"project"/k,src)
        side = []
        if name == "resources":
            side = [SIDE+"=I/"+SIDE]
            put(i/name/SIDE,b"fixture-only: no real image")
        obj = f.create(name,"r01",keys,side)
        seal = folder/name/"seals"/"r01.json"
        put(seal,f.canonical(obj))
        _, pin = f.verify(name,"r01",f.digest(seal))
        inputs[name] = name+":r01:"+pin
    return inputs


def readonly_and_build(specs):
    old = f.index()
    checks = {
        "parent traversal": "../outside.gd", "absolute drive": "X:/foo.gd",
        "mixed separators": r"motion\bridge.gd", "ADS": "motion/foo:helper", "reserved": "con.txt",
        "short names": "MOTION~1/alias.gd", "bad segment": "r/a./b", "hidden": ".godot/uid_cache.bin",
    }
    for name, path in checks.items():
        deny(name, lambda:f.relative(path))
    deny("case collision",lambda:m.paths({"Alpha.gd","alpha.gd"}))
    deny("file directory shadow",lambda:m.paths({"a/b","a/b/c"}))
    deny("incomplete include", lambda:a.validate_links({"a.gdshader":b'#include "res://no.inc"'},set()))
    deny("wrong owner",lambda:f.member("title","formal/player.gd",old))
    deny("duplicate member",lambda:f.create("bridge","r02",["motion/bridge.gd"]*2,[]))
    deny("sidecar over control",lambda:f.create("resources","r02",[],[PACK+"=I/"+SIDE]))
    deny("foreign root script",lambda:f.member("bridge","prelude_stage_03.gd",old))
    deny("foreign shader",lambda:f.member("events","routes/eyes/skin.gdshaderinc",old))
    deny("QA owner",lambda:m.diagnostic("identity","trace01",{"a.gd":b"# QA"}))
    deny("wrong base seal",lambda:f.verify("bridge","r01","f"*64))
    deny("unresolved preload",lambda:m.diagnostic("metrics","bad",{"qa.gd":b'const X=preload("res://absent.gd")'}))
    result = m.diagnostic("metrics","meter01",{"qa.gd":b"extends Node\n"})
    passed("QA marker",m.MARKER in m.pk.parse(result.read_bytes()))
    deny("frozen QA output",lambda:m.diagnostic("metrics","meter01",{"qa.gd":b"extends Node\n"}))
    deny("missing release modules",lambda:a.recipe("test", [specs["bridge"]], GUIDE))
    deny("duplicate module",lambda:a.recipe("test", [specs["bridge"]]*2, None))
    pins = list(specs.values())
    obj,pin = a.build("trial",pins,GUIDE)
    folder = f.RUNS/"trial"
    denied = lambda:a.audit("trial",pin,sources=True)
    denied()
    passed("ten module set",len(obj["modules"]) == 10 and len(obj["sidecars"]) == 1)
    deny("frozen candidate",lambda:a.build("trial",pins,GUIDE))
    deny("wrong release SHA",lambda:p.release_spec("trial","a"*64,obj["pck"]))
    deny("wrong PCK SHA",lambda:p.release_spec("trial",pin,"a"*64))
    deny("wrong manifest SHA",lambda:a.audit("trial","b"*64,sources=False))
    replay, _, _ = a.recipe("trial",list(reversed(pins)),GUIDE)
    passed("order independent", f.canonical(replay) == f.canonical(obj))
    passed("one copy of sidecar", not (folder/SIDE).exists())
    t = (folder/DOC).read_text(encoding="utf-8")
    passed("attribution, title, rings, sidecar, recovery", all(k in t for k in (
        "来自个人汉化者AlbireoSaya 模型&工具:Deepseek v4.1 flash+ZCode", "风中的阳伞", "羽毛圆环",
        "动态效果", "原声开合嘴型", "从RC01导入个人进度", SIDE)))
    raw = (folder/PACK).read_bytes()
    members = m.pk.parse(raw)
    passed("native preservation", m.MARKER not in members and len(members) == obj["members"] and
        all(f.sha(members[k]) == v["sha256"] for k,v in old.items() if k not in obj["overlay"]))
    # Corrupt only this disposable candidate and inputs, then restore exactly.
    for k in (PACK,DOC):
        item = folder/k
        original = item.read_bytes()
        with item.open("ab") as stream:
            stream.write(b"x")
        deny("changed "+k,lambda:a.audit("trial",pin,sources=False))
        item.write_bytes(original)
    for item in (f.F/"voice/project/motion/voice/curves.bin", f.I/"resources"/SIDE):
        original = item.read_bytes()
        item.write_bytes(b"changed")
        deny("changed source "+item.name,denied)
        a.audit("trial",pin,sources=False)
        item.write_bytes(original)
    passed("archive independent of inputs")
    return obj,pin


def cutover(stack, obj, pin):
    test = f.subdirectory(f.RUNS,"fake_install")
    initial = b.backups()
    for k in initial:
        if k in (PACK, DOC):
            p.durable_copy(f.BASE/"backup"/k,test/k,initial[k])
        else:
            put(test/k,b"fixture: not executable")
            initial[k] = f.facts(test/k)
    for k in f.DIRS:
        f.subdirectory(test,k)
    marker = test/"formal_data/sample.json"
    put(marker,b"{}")
    mark = f.facts(marker)
    def required(game):
        f.require(game == test and f.facts(marker) == mark, "fixture data mismatch")
    stack.enter_context(patch.object(b,"registered",required))
    stack.enter_context(patch.object(p,"backups",lambda **kw:initial))
    stack.enter_context(patch.object(p,"GAME",test))
    f.require(p.GAME != f.GAME and p.GAME.is_relative_to(f.RUNS), "test target")
    # A QA run on another desktop may legitimately make live process state indeterminate.
    # Test both policy responses explicitly. File/handle tests below use the real NTFS operations.
    guard = stack.enter_context(patch.object(p.subprocess,"run",return_value=SimpleNamespace(returncode=1)))
    deny("busy or unreadable process", lambda:p.stopped(test))
    guard.return_value = SimpleNamespace(returncode=0)
    target = p.desired(obj,initial)
    after = f.RUNS/"trial"
    sources = {PACK:after/PACK,DOC:after/DOC,SIDE:f.I/"resources"/SIDE}
    order = [SIDE,DOC,PACK]
    def call(action,confirmation=None):
        p.publish(SimpleNamespace(action=action, label="trial", sha256=pin,pck=obj["pck"],
                                confirm=confirmation or action+"-trial"))
    with patch.object(p.shutil, "disk_usage", return_value=SimpleNamespace(free=1)):
        deny("insufficient volume", lambda:p.capacity(initial,target,order))
    with p.locked(test/p.EXE,initial[p.EXE]) as exe:
        deny("exclusive executable",lambda:p.exclusive_or_absent(test/p.EXE,initial[p.EXE]))
        with (test/PACK).open("rb") as held:
            deny("held PCK",lambda:p.exclusive_or_absent(test/PACK,initial[PACK]))
        for i,k in enumerate(order):
            tx=f.subdirectory(f.RUNS,"interrupted-"+str(i))
            def failure(which):
                f.require(which != k,"controlled interruption")
            deny("failure after "+k,lambda:p.transition(test,initial,target,sources,order,tx,exe,inject=failure))
            passed("self rollback after "+k,(tx/"reverted.json").exists() and b.inventory(test,exe)==initial)
    marker.write_bytes(b"data drift")
    deny("index drift",lambda:b.inventory(test))
    marker.write_bytes(b"{}")
    deny("unrelated recovery file",lambda:p.assert_state(initial|{"unknown":{}},initial,target,"recover"))
    deny("unknown recovery PCK",lambda:p.assert_state(initial|{PACK:{}},initial,target,"recover"))
    deny("non-baseline update",lambda:p.assert_state(target,initial,target,"install"))
    deny("unapproved transition",lambda:call("install","wrong"))
    call("preflight")
    call("install")
    call("installed")
    passed("installed set and independent copies",b.inventory(test)==target and all(
        not (test/k).samefile(sources[k]) for k in order))
    reverse = [PACK,DOC,SIDE]
    originals = {k:f.BASE/"reserve"/k for k in (PACK,DOC)}
    with p.locked(test/p.EXE,initial[p.EXE]) as exe:
        for i,k in enumerate(reverse):
            tx=f.subdirectory(f.RUNS,"cancel-revert-"+str(i))
            def reverse_failure(which):
                f.require(which != k,"controlled withdrawal interruption")
            deny("withdraw failure after "+k,lambda:p.transition(test,target,initial,originals,
                    reverse,tx,exe,inject=reverse_failure))
            passed("failed rollback restores installed "+k,
                   (tx/"reverted.json").exists() and b.inventory(test,exe)==target)
    # Only the pinned manifest and F0 remain available for the rollback.
    for k in (PACK,DOC):
        (after/k).rename(f.RUNS/("offline-"+k))
    (after/"seals").rename(f.RUNS/"offline-seals")
    (f.I/"resources"/SIDE).rename(f.I/"resources"/"retired.assets")
    call("rollback")
    passed("rollback without candidate, seals or sidecar source",b.inventory(test)==initial)
    p.durable_copy(f.I/"resources"/"retired.assets",test/SIDE,target[SIDE])
    p.durable_copy(f.RUNS/("offline-"+DOC),f.RUNS/"temp-doc",target[DOC])
    os.replace(f.RUNS/"temp-doc",test/DOC)
    call("recover")
    passed("partial-state restore",b.inventory(test)==initial and f.facts(marker)==mark)
    held = list((f.RUNS/"transactions").glob("*/prior/"+SIDE))
    passed("prior sidecars retained",len(held)==2 and all(f.facts(k)==target[SIDE] for k in held))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--record",metavar="LABEL")
    args=parser.parse_args()
    passed("settings02 checkpoint", f.sha(b.verify_checkpoint())==a.CHECKSUM)
    with tempfile.TemporaryDirectory(prefix="release-fixture-",dir=f.RUNS) as scratch, ExitStack() as stack:
        specs=fixture(stack,Path(scratch))
        obj,pin=readonly_and_build(specs)
        cutover(stack,obj,pin)
        for module in ("startup","streaming"):
            qa=m.diagnostic(module,"r01",{"formal/title_startup.gd":b"extends Node\n"})
            passed(module+" isolated and omitted from production",
                   module not in f.MODULES and qa.is_relative_to(f.I/module) and
                   m.MARKER in m.pk.parse(qa.read_bytes()))
    passed("scratch cleaned",not Path(scratch).exists())
    result={"fixture_only":True,"engine":False,"installed":False,"process_status":"simulated busy and closed","exclusive_locks":"real fixture files","checkpoint":a.CHECKSUM,
            "guide":GUIDE,"fixture_pck":obj["pck"],"checks":tests,
            "tools":{q.name:f.digest(q) for q in sorted(f.HERE.glob("*.py"))}}
    print("PASS",len(tests),"fixture only",f.sha(f.canonical(result)))
    if args.record:
        f.emit(f.RUNS/(f.version(args.record)+".json"),f.canonical(result))


if __name__=="__main__":
    main()
