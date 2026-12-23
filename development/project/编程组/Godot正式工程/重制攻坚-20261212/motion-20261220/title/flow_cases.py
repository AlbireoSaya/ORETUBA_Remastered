"""Exercise a small Python-compatible subset of our two control scripts.
Only these local files are translated. All engine objects below are doubles.
The GDScript grammar check is separate. This is not an engine execution.
"""
from types import SimpleNamespace as Box
import ast
import math
import re


def bind(text, names, scope):
    """Reuse the actual branch/statement order. Reject unknown syntax."""
    names=set(names)
    members=re.findall(r'^var (_\w+)',text,re.M)
    tx=[]
    for name,args,body in re.findall(r'^(?:static )?func (\w+)\((.*?)\) -> .*?:\n((?:\t.*\n|\n)+)',text+"\n",re.M):
        if name not in names:
            continue
        names.remove(name)
        args=", ".join(a.split(":")[0] for a in args.split(","))
        tx.append(f"def {name}({args}):")
        if members:
            tx.append("\tglobal "+",".join(members))
        body=re.sub(r'\bvar (\w+): Array\[String\] = \[\]',r'\1 = []',body)
        body=re.sub(r'\bvar (\w+)(?:: \w+)?\s*:?= ',r'\1 = ',body)
        body=re.sub(r'\bfor (\w+): (?:String|Dictionary) in ',r'for \1 in ',body)
        body=re.sub(r'\b(true|false|null)\b',lambda m:dict(true="True",false="False",null="None")[m[1]],body)
        body=re.sub(r'\b(\w+(?:\(\))?)\.is_empty\(\)',r'(not \1)',body)
        body=re.sub(r'\b(\w+)\.size\(\)',r'len(\1)',body)
        body=body.replace("result.assign(","result.extend(").replace(" as Node","")
        body=body.replace("textures is Dictionary","isinstance(textures,dict)")
        body=body.replace("textures.get(path) as Texture2D","cast_texture(textures.get(path))")
        tx.append(body)
    assert not names,names
    tree=ast.parse("\n".join(tx))
    for n in ast.walk(tree):
        assert not isinstance(n,(ast.Import,ast.ImportFrom,ast.With,ast.Lambda,ast.ClassDef,ast.While,ast.Try))
        assert not isinstance(n,ast.Attribute) or "__" not in n.attr
        assert not isinstance(n,ast.Name) or "__" not in n.id
    scope["__builtins__"]={"str":str,"int":int,"float":float,"len":len,"isinstance":isinstance,"dict":dict}
    exec(compile(tree,"local_title_subset","exec"),scope)
    return scope


class Texture:
    def __init__(self,size):
        self.dim=size

    def get_size(self):
        return self.dim


class Panel:
    def __init__(self):
        self.alive=True
        self.children=[]

    def is_visible_in_tree(self):
        return self.alive

    def add_child(self,node):
        self.children.append(node)

    def move_child(self,node,slot):
        assert slot==0 and node in self.children


class Page:
    def __init__(self):
        self.elapsed=0
        self.ticks=0
        self.live=False
        self.ready=False
        self.retired=False
        self.broken=False

    def setup(self,id,textures):
        self.id=id
        self.textures=textures

    def prepare(self):
        if self.broken:
            return -1
        if self.ready:
            return 1
        self.ready=True
        return 0

    def retire(self):
        self.textures=None
        self.retired=True
        self.live=False

    def set_meta(self,key,id):
        assert key=="title_id" and id==self.id

    def show(self):
        assert not self.retired and self.ready
        self.live=True

    def time_seconds(self):
        return self.elapsed

    def tick(self,dt,hover):
        assert self.live
        self.elapsed+=dt
        self.ticks+=1

    def is_visible_in_tree(self):
        return self.live


class Assets:
    def __init__(self):
        self.calls=[]
        self.tid=-1
        self.next=None
        self.cancelled=[]
        self.reject=False

    def has_method(self,key):
        return key in ("request_title","poll_title","cancel_title")

    def call(self,key,arg):
        if key=="request_title":
            self.calls.append(arg)
            if self.reject:
                return -1
            self.tid=len(self.calls)
            return self.tid
        assert arg==self.tid and arg>=0
        if key=="cancel_title":
            self.cancelled.append(arg)
            self.tid=-1
            self.next=None
            return
        assert key=="poll_title"
        if self.next is not None:
            self.tid=-1
            out,self.next=self.next,None
            return out
        return None


class Layout:
    def __init__(self):
        self.position=""
        self.holding=False
        self.base=True

    def show_base(self):
        self.base=True

    def apply(self,id):
        assert not self.holding
        self.position=id
        self.base=False

    def pressed(self):
        return self.holding

    def restore(self):
        assert not self.holding
        self.base=True
        self.position=""


def run_controller(controller,scenes,constant,rows):
    defs=bind(scenes,["paths","complete"],{
        **{k:constant(scenes,k) for k in ["IDS","EXTRA","ROUTES"]},
        "cast_texture":lambda t:t if isinstance(t,Texture) else None,"Vector2":lambda x,y:(x,y),
    })
    stats={"allowed":0,"locked":0,"invalid_textures":0,"revoked":0,"cadence":0,"other":0}
    runtime=bind(controller,["_admitted","_title_visibility","_processing","configure","reset",
        "_window_focus","_blocked","_process","_prepare","set_paused","active_count","_visible_id","snapshot"],{
        "self":None,"RATES":constant(controller,"RATES"),"Scenes":Box(**defs),"Painting":Box(new=Page),
        "is_instance_valid":lambda obj:obj is not None, "clampi":lambda x,l,h:min(h,max(l,x)),
        "clampf":lambda x,l,h:min(h,max(l,x)),"minf":min,"maxf":max,"floorf":math.floor,
        "set_process":lambda active:runtime.update(processing=active),
        "Motion":Box(service=lambda node,key:runtime["service"] if key=="resources" else None,
                     title_choices=lambda host:[{"id":x} for x in runtime["allowed"]]),
    })
    def init():
        load=Assets()
        runtime.update(_requested="",_shown="",_mode="",_restore_pending=False,_paused=False,_unfocused=False,
            _elapsed=0.,_credit=0.,_hz=0,_ticket=-1,_painting=None,_layout=Layout(),_resources=None,
            _panel=Panel(),_card=Box(visible=False),_host=Box(has_node=lambda key:runtime["sheet"]),
            _continue=Box(is_visible_in_tree=lambda:True,disabled=False,is_hovered=lambda:False),
            processing=False,sheet=False,allowed=list(rows),service=load)
        return load
    def frame(n=1,rate=60):
        for _ in range(n):
            if runtime["processing"]:
                runtime["_process"](1/rate)
    def config(id,**changes):
        runtime["configure"]({"title_id":id,"title":True,"resources":True,"mode":"standard",**changes})
    def fallback():
        assert runtime["snapshot"]()["title_id"]==""
        assert runtime["active_count"]()==0
        assert runtime["_layout"].base and runtime["_painting"] is None and runtime["_ticket"]==-1
        assert all(x.retired and not x.live and x.textures is None for x in runtime["_panel"].children)
    def supplied(id):
        return {part["path"]:Texture(part["size"]) for part in rows[id]}
    def load(id,mode="standard"):
        config(id,mode=mode)
        frame()
        assert runtime["service"].calls[-1]==list(supplied(id))
        frame(2)
        assert runtime["_painting"] is None
        runtime["service"].next=supplied(id)
        frame(3)
        assert runtime["snapshot"]()["title_id"]==id and runtime["active_count"]()==1
        assert sum(x.live for x in runtime["_panel"].children)==1
    for id in rows:
        refs=supplied(id)
        assert defs["paths"](id)==list(refs)
        assert defs["complete"](id,refs)
        for key in refs:
            for val in [None,"bad",Texture((800,600))]:
                assert not defs["complete"](id,{**refs,key:val})
                stats["invalid_textures"]+=1
            assert not defs["complete"](id,{k:v for k,v in refs.items() if k!=key})
            stats["invalid_textures"]+=1
        assert not defs["complete"](id,{**refs,"unused":Texture((1934,1450))})
        stats["invalid_textures"]+=1
        a=init()
        runtime["allowed"].remove(id)
        config(id);frame(2);fallback()
        assert not a.calls
        stats["locked"]+=1
        for stop in (0,1,2):
            a=init();config(id)
            if stop:
                frame();a.next=refs
            if stop==2:
                frame(2)
            runtime["allowed"]=[]
            frame(4);fallback()
            assert not any(x.live for x in runtime["_panel"].children)
            stats["revoked"]+=1
        for mode,hz in [("low",12),("standard",24),("high",30)]:
            a=init();load(id,mode);stats["allowed"]+=1
            for fps in (30,60,120):
                before=runtime["_painting"].ticks
                frame(fps,fps)
                assert runtime["_painting"].ticks-before==hz,(id,hz,fps)
                stats["cadence"]+=1
            stamp=runtime["snapshot"]()["clock"]
            for pause,play in [
                (lambda:runtime["set_paused"](True),lambda:runtime["set_paused"](False)),
                (lambda:runtime["_window_focus"](False),lambda:runtime["_window_focus"](True)),
                (lambda:setattr(runtime["_card"],"visible",True),lambda:setattr(runtime["_card"],"visible",False)),
                (lambda:runtime.update(sheet=True),lambda:runtime.update(sheet=False))]:
                pause();frame(20)
                assert runtime["snapshot"]()["paused"] and runtime["active_count"]()==0
                assert runtime["snapshot"]()["clock"]==stamp and runtime["_visible_id"]()==id
                play()
            frame(10)
            assert runtime["snapshot"]()["clock"]>stamp
            runtime["_panel"].alive=False;runtime["_title_visibility"]();fallback()
            runtime["reset"]("repeat");fallback()
    for id,kw in [("",{}),("auto",{}),("unknown",{}),("../../asu21",{}),("ASU21",{}),
                  ("asu21",{"title":False}),("asu21",{"resources":False}),("asu21",{"mode":"static"})]:
        a=init();config(id,**kw);frame(4);fallback()
        assert not a.calls
        stats["other"]+=1
    id="asu21"
    a=init();config(id);frame()
    config("asu20");frame()
    assert a.cancelled==[1] and a.calls[-1]==list(supplied("asu20"))
    a.next=supplied(id);frame();fallback()
    a=init();config(id);frame()
    config(id,mode="high");frame()
    assert a.cancelled==[1] and a.tid==2
    a.next=supplied(id);frame(3);assert runtime["_visible_id"]()==id
    runtime["_layout"].holding=True;config("auto");fallback()
    assert runtime["_layout"].position==id
    runtime["_layout"].holding=False;frame()
    assert runtime["_layout"].position==""
    a=init();config(id);frame()
    runtime["_layout"].holding=True;a.next=supplied(id);frame(5)
    assert runtime["_visible_id"]()=="" and runtime["_layout"].base
    runtime["_layout"].holding=False;frame()
    assert runtime["_visible_id"]()==id
    runtime["set_paused"](True);runtime["allowed"]=[];config(id);fallback()
    a=init();runtime["service"]=None;config(id);frame();fallback()
    a=init();a.reject=True;config(id);frame();fallback()
    a=init();config(id);frame();a.next={};frame();fallback()
    a=init();config(id);frame();a.next=supplied(id);frame()
    runtime["_painting"].broken=True;frame();fallback()
    a=init()
    for scene in rows:
        load(scene)
    runtime["reset"]("quit");fallback()
    stats["other"]+=10
    return stats
