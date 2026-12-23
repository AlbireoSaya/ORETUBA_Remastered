"""Replay rapid A→B→C cancellation through sealed r01 controller branches.

The pool and renderer are deterministic doubles. No PNGs are decoded, no
worker actually starts, and no GPU, timing or memory conclusions are implied.
"""
from collections import Counter
import importlib.util
import json
import math
import re
from types import SimpleNamespace as Box

from baseline import F, digest, require, sealed

HELPER = F/"title/flow_cases.py"
require(digest(HELPER) == "0fb2ef0628b8ab02177894124c9220afcdf941e6934a0f561d12f5149cc142d2", "adapter")
spec = importlib.util.spec_from_file_location("sealed_subset",HELPER)
gc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gc)


def constant(text,key):
    part = text.split("const "+key+" := ",1)[1]
    return json.JSONDecoder().raw_decode(re.sub(r",\s*}", "}",part))[0]


class Job:
    complete = False
    decoded = None

    def done(self):
        return self.complete

    def run(self):
        self.decoded = gc.Texture(self.request["size"])
        self.decoded.origin = (self.ticket,self.key)
        self.complete = True


class Trace:
    def __init__(self):
        code = sealed()
        t = code["motion/title.gd"].decode()
        sc = code["motion/title/scenes.gd"].decode()
        r = code["motion/resources.gd"].decode()
        self.scene = gc.bind(sc,["paths","complete"],{
            **{k:constant(sc,k) for k in ["IDS","EXTRA","ROUTES"]},
            "cast_texture":lambda q:q if isinstance(q,gc.Texture) else None,"Vector2":lambda x,y:(x,y),
        })
        self.title = gc.bind(t,["_admitted","_processing","configure","reset","_window_focus",
            "_blocked","_process","_prepare","set_paused","_visible_id"],{
            "self":None,"RATES":constant(t,"RATES"),"Scenes":Box(**self.scene),
            "Painting":Box(new=gc.Page),"is_instance_valid":lambda q:q is not None,
            "clampi":lambda x,l,h:min(h,max(l,x)),"clampf":lambda x,l,h:min(h,max(l,x)),
            "minf":min,"maxf":max,"floorf":math.floor,
            "set_process":lambda active:self.title.update(processing=active),
            "Motion":Box(service=lambda node,key:self if key=="resources" else None,
                         title_choices=lambda host:[dict(id=x) for x in self.scene["IDS"]]),
        })
        # poll_title only removes queue heads, and _allowed limits the length
        # to three. Iterating over the original count preserves this loop.
        substitutes = {
            "while not _queue.is_empty():":"for row_number in range(len(_queue)):",
            "_queue.pop_front()":"_queue.pop(0)",
            "if not paths.has(root+str(stem)+\".png\"):":"if root+str(stem)+\".png\" not in paths:",
            "Assets.LIMITS.has(next_mode)":"(next_mode in Assets.LIMITS)",
        }
        for before,after in substitutes.items():
            require(r.count(before)==1,before)
            r = r.replace(before,after)
        self.resources = gc.bind(r,["configure","available","set_paused","_cancel","_process",
            "cancel_title","_allowed","request_title","_reject","poll_title"],{
            "GROUPS":constant(r,"GROUPS"),"SINGLE":constant(r,"SINGLE"),"OK":0,"range":range,
            "set_process":lambda active:self.resources.update(processing=active),
            "Assets":Box(LIMITS=["low","standard","high","static"],configure=lambda mode:None,
                         available=lambda:True,_existing=lambda desc:None,
                         title_descriptor=lambda path:{"size":(1600,1200) if path.endswith("tl2_bg1.png") else (1934,1450)}),
            "ImageJob":Box(new=Job),"WorkerThreadPool":Box(add_task=self.add,wait_for_task_completion=self.wait),
            "ImageTexture":Box(create_from_image=self.upload),
        })
        self.count = Counter()

    def initialise(self, reverse):
        self.title.update(_requested="",_shown="",_mode="",_restore_pending=False,_paused=False,_unfocused=False,
            _elapsed=0.,_credit=0.,_hz=0,_ticket=-1,_painting=None,_layout=gc.Layout(),_resources=None,
            _panel=gc.Panel(),_card=Box(visible=False),_host=Box(has_node=lambda key:False),
            _continue=Box(is_visible_in_tree=lambda:True,disabled=False,is_hovered=lambda:False),processing=False)
        self.resources.update(_scene="",_mode="static",_paused=False,_ticket=-1,_nonce=0,
                              _queue=[],_out={},_job=None,_decoded_count=0,_rejected=0,processing=False)
        self.worker = None
        self.reverse = reverse
        self.label = ""

    def has_method(self,name):
        return name in self.resources

    def call(self,name,*args):
        return self.resources[name](*args)

    def add(self,run,_priority,_name):
        require(self.worker is None, "more than one live task")
        self.worker = run.__self__
        self.count["jobs"] += 1
        return self.count["jobs"]

    def wait(self,task):
        require(self.worker is not None and self.worker.task==task and self.worker.done(), "blocking wait")
        self.count["joined"] += 1
        if self.worker.ticket != self.resources["_ticket"]:
            self.count["late_results"] += 1
        self.worker = None
        return 0

    def upload(self,texture):
        ticket,path = texture.origin
        require(ticket==self.resources["_ticket"] and path in self.scene["paths"](self.label),
                "stale image upload, including a same-key re-selection")
        self.count["uploads"] += 1
        return texture

    def select(self,label):
        self.label = label
        policy = dict(title=bool(label),resources=bool(label),mode="low",title_id=label)
        for ctrl in (self.resources,self.title):
            ctrl["configure"](policy)
        self.check()

    def check(self):
        t,r = self.title,self.resources
        require(len(r["_queue"])<=3 and len(r["_out"])<=2 and self.worker is r["_job"], "bounded work")
        require(all(img.origin[0]==r["_ticket"] for img in r["_out"].values()), "old partial texture")
        live = [item for item in t["_panel"].children if item.live]
        require(len(live)<=1 and t["_layout"].base==(not live), "two simultaneous paintings or missing fallback")
        require(all(not obj.live and obj.textures is None for obj in t["_panel"].children if obj.retired), "retired")
        if live:
            require(live[0].id==self.label==t["_visible_id"](), "stale show")
            require(all(img.origin==(r["_nonce"],path) for path,img in live[0].textures.items()), "mixed generations")

    def frame(self):
        order = (self.title,self.resources) if self.reverse else (self.resources,self.title)
        for ctrl in order:
            if ctrl["processing"]:
                ctrl["_process"](1/60)
        self.check()

    def finish(self):
        for _ in range(11):
            if self.worker and not self.worker.done():
                self.worker.run()
            self.frame()
            if self.title["_visible_id"]()==self.label and not self.worker:
                break
        require(self.title["_visible_id"]()==self.label and self.worker is None, "last requested scene lost")
        require(not self.resources["_out"] and not self.resources["_queue"] and self.resources["_ticket"]==-1,
                "undelivered resources")

    def test(self,a,b,c,completed,reverse):
        self.initialise(reverse)
        self.select(a)
        self.frame()
        self.frame()
        for _ in range(completed):
            self.worker.run()
            self.frame()
        late = self.worker
        require(late and len(self.resources["_out"])==completed, "interruption point")
        self.select(b)
        self.frame()
        ticket_b = self.title["_ticket"]
        self.frame()
        require(self.worker is late and not self.resources["_out"] and ticket_b>late.ticket, "old task queued")
        self.select(c)
        self.frame()
        if c:
            require(self.title["_ticket"]>ticket_b, "ticket not advanced")
        for stale in (late.ticket,ticket_b):
            require(self.call("poll_title",stale)=={}, "stale poll")
            self.call("cancel_title",stale)
        self.frame()
        require(self.worker is late and not self.resources["_out"], "old task still active")
        late.run()
        self.finish()
        self.select("")
        self.finish()
        self.count["scenarios"] += 1
        self.count["last_static" if not c else "same_key" if a==c else "third_scene"] += 1
        if completed:
            self.count["partial_cancel"] += 1


def collect():
    run = Trace()
    ids = run.scene["IDS"]
    for a in ids:
        for b in ids:
            if b==a:
                continue
            other = next(k for k in ids if k not in (a,b))
            for c in (a, other, ""):
                for progress in range(len(run.scene["paths"](a))):
                    for reverse in (False,True):
                        run.test(a,b,c,progress,reverse)
    stats = run.count
    require(stats["jobs"]==stats["joined"]==stats["uploads"]+stats["late_results"], "task accounting")
    require(stats["scenarios"]==stats["late_results"], "missing late arrival")
    return dict(adapter=digest(HELPER), counts=dict(stats))


if __name__ == "__main__":
    print(json.dumps(collect(),indent=2))
