"""All accepted r02 routes, with an explicit physical preference change and delayed post-story smoke wiring."""
from __future__ import annotations
import hashlib
from pathlib import Path
import sys

import combined
import isolate
import regress as base
import r02
from regress import need,sha,exact,HERE,F,WORK

DIR=WORK/"r04-probe"
PROBE=DIR/"regression.gd"


def source():
    template=r02.source().decode("utf8")
    instructions=[
        ('\tif run_mode!="base":prefs["motion_quality"]="off" if run_mode=="off" else "high"\n',''),
        ('\tui._apply_preferences()\n\tawait wait_s(.25)\n\tmatch scenario:',
         '''	ui._apply_preferences()
	if run_mode!="base":
		var desired:="off" if run_mode=="off" else "high"
		ui.preferences._change("motion_quality",desired)
		await wait_s(.25)
		var selected:=_module(game.get_node_or_null("MotionBridge"))
		data.actual=selected
		if not check(ui.values.get("motion_quality")==desired and selected.get("mode")==("static" if desired=="off" else "high"),"quality"):
			finish()
			return
	else:
		await wait_s(.25)
	match scenario:'''),
        ('var until:=Time.get_ticks_msec()+45000','var until:=Time.get_ticks_msec()+140000'),
    ]
    for old,new in instructions:
        need(template.count(old)==1,"unexpected template")
        template=template.replace(old,new)
    return template.encode("utf8")


def main():
    need(sha(exact(HERE/"r02.py"))=="de3efba1213cc80f7e3cbc4b5cf0c606ac74cf0e3acf1a0ef208100098cd8328","sealed r02")
    content=source()
    if sys.argv[1:]==["seal"]:
        combined.parse_gd(content)
        DIR.mkdir()
        with (exact(DIR,WORK)/"regression.gd").open("xb") as target:target.write(content)
        print("probe",sha(PROBE))
        return
    need(sha(exact(PROBE,DIR))==hashlib.sha256(content).hexdigest(),"frozen probe")
    if sys.argv[1:]==["audit"]:
        print({p.name:sha(p) for p in (Path(__file__),PROBE,HERE/"r02.py",HERE/"combined.py",HERE/"isolate.py")})
        return
    need(sys.argv[1]=="run" and "--scheduled" in sys.argv,"scheduled QA only")
    if "--delta" in sys.argv:
        ix=sys.argv.index("--delta")
        need(sys.argv[5]!="base","candidate required")
        combined.authorize(sys.argv[ix+1])
        del sys.argv[ix:ix+2]
    else:
        need(sys.argv[5]=="base","approved delta hash required")
    if "--actors-qa" in sys.argv:
        need(sys.argv[5:9]==["live","routes","--case","poses"] and sys.argv.count("--actors-qa")==1,"post-story only")
        pin=sys.argv[sys.argv.index("--actors-qa")+1]
        base.ACTORS_QA=exact(F/"actors/tests/turns03.gd",F/"actors/tests")
        need(sha(base.ACTORS_QA)==pin and len(pin)==64,"signed turns03 required")
    original=base.audit
    base.audit=lambda:original()|{"r04":{p.name:sha(p) for p in
                    (Path(__file__),HERE/"r02.py",HERE/"combined.py",HERE/"isolate.py",HERE/"regression.gd")}}
    base.PROBE=PROBE
    base.main()


if __name__=="__main__":
    main()
