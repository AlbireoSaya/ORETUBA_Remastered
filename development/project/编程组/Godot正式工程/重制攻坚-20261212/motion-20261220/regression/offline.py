"""r01 non-engine checks. Synthetic cards stay in memory and cannot become launch receipts."""
import contextlib
from copy import deepcopy
import io
import json
import re
import sys

import regress as test


def rejected(name, fn):
    try:
        fn()
    except RuntimeError:
        return name
    raise RuntimeError(f"Negative control accepted: {name}")


def shape(text):
    # Delimiters and direct API references only. GDScript compilation belongs to the scheduled release.
    code=re.sub(r'"(?:\\.|[^"\\])*"|#[^\n]*', '', text)
    stack=[]
    for c in code:
        if c in '([{':
            stack.append(c)
        elif c in ')]}':
            test.need(stack and stack.pop()=='([{'[')]}'.index(c)], 'mismatched delimiter')
    test.need(not stack, 'unclosed block')
    funcs=re.findall(r'^func (\w+)\(', code, re.M)
    test.need(len(set(funcs))==len(funcs), 'duplicate GDScript declarations')
    api={}
    for obj,src in (("game","formal/player.gd"),("nav","formal/navigation.gd"),
                    ("game._presentation","formal/presentation.gd"),("ui","formal/ui/player_ui.gd")):
        symbols=set(re.findall(r"\b"+re.escape(obj)+r"\.(\w+)\(",code))
        builtins={"is_node_ready","get_node_or_null","get_node","has_node"}
        source=test.exact(test.I/"base/project"/src)
        available=set(re.findall(r"^func (\w+)\(",source.read_text("utf8"),re.M))
        test.need(symbols-builtins<=available,f"method contract drift {obj}")
        api[obj]={"functions":sorted(symbols-builtins),"sha256":test.sha(source)}
    return {"functions":len(funcs),"methods":api}


def synthetic():
    def actor(c):
        return {"character_id":c,"ready":True,"mode":"dynamic","vertices":25,
                "id":c,"target":c,"pose_pending":False}
    voice={"playing":True,"paused":False,"bus":"FormalVoice","stream":"one","start":1}
    good=dict(tag="change942",live_nodes=2,actor_count=2,active_mesh=2,pixels_changed=True,moving=2,
              policy=dict(scope="story",paused=False,seeking=False),bindings=[1,2],voice=voice.copy(),
              actors=[actor("asu"),actor("kaz")],samples=[
                  dict(frame=n,hash=str(n),voice=voice.copy(),mouths=dict(asu=0,kaz=n/4),
                       motion_voice=dict(character_id="kaz",active=True,level=n/4)) for n in range(4)])
    test.verify_motion(good,2)
    controls=[]
    for field,value in {"live_nodes":0,"actor_count":1,"active_mesh":0,"pixels_changed":False,"moving":1,
                        "bindings":[],"actors":[actor("kaz")],"policy":dict(scope="story",paused=True,seeking=False)}.items():
        controls.append(rejected("motion:"+field,lambda:test.verify_motion(good|{field:value},2)))
    for field,value in {"frame":0,"hash":"static","voice":voice|dict(start=2),"mouths":dict(asu=.3,kaz=.4),
                        "motion_voice":dict(character_id="asu",active=True,level=1)}.items():
        bad=deepcopy(good)
        for s in bad["samples"]:
            s[field]=value
        controls.append(rejected("sample:"+field,lambda:test.verify_motion(bad,2)))
    quiet=deepcopy(good)
    quiet["tag"]="asu"
    quiet["actors"]=[actor("asu")]
    for row in quiet["samples"]:
        row.update(mouths={"asu":0},motion_voice={})
    test.verify_motion(quiet,1)
    quiet["samples"][2]["mouths"]["asu"]=.8
    controls.append(rejected("offscreen-speaker",lambda:test.verify_motion(quiet,1)))
    return controls


def main():
    test.need(sys.dont_write_bytecode and len(sys.argv) in (1,2),"python -B offline.py [new-label]")
    audit=test.audit()
    test.need(audit["scripts"]["regression.gd"]=="f84c4a5a92c0bcbd64fca703a7b9cf749947ac6e30d79a9fbc56fa1ab52c3321"
              and audit["scripts"]["regress.py"]=="555c6c9151b8fc5ceceaa2471b12710032444e0d4a0b554b5fb43aaaafda7422",
              "r01 changed")
    out=io.StringIO()
    with contextlib.redirect_stdout(out):
        test.selftest()
    compare=json.loads(out.getvalue())
    scripts=shape(test.PROBE.read_text("utf8"))
    extra=synthetic()
    sources=[]
    for filename,props in test.read(test.I/"base/root.json").items():
        if filename.endswith((".exe",".dll",".gd",".pck")) and filename!=test.PACK:
            src=test.exact(test.SHARED/"host"/filename)
            test.need(test.sha(src)==props["sha256"] and not src.samefile(test.APP/filename),filename)
            sources.append(filename)
    for folder in ("formal_data","np-media","prelude-source"):
        test.need(test.exact(test.APP/folder,test.APP).is_dir(),folder)
    summary=dict(offline_only=True,scripts=audit["scripts"],test_sha=test.sha(test.HERE/"offline.py"),
                 scenarios=len(test.CASES),chapters=len(audit["checked"]),old_static=len(test.ARCHIVE),
                 negatives=compare["negative_controls"]+len(extra),shared_binaries=len(sources))
    if len(sys.argv)==2:
        target=test.WORK/(test.leaf(sys.argv[1])+".json")
        test.emit(target,dict(summary=summary,shape=scripts,audit=audit,synthetic_negative_cases=extra,
                              original_compare_cases=compare["negative_controls"],shared_files=sources))
        test.need(test.read(target)["summary"]==summary,"readback")
    print(json.dumps(summary,ensure_ascii=False))


if __name__=="__main__":
    main()
