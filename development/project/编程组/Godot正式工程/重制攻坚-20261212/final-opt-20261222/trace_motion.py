"""Transient main-thread marks. Never part of the application pack."""
from profile_motion import *
from build import overwrite_scratch
import struct,collections
PATCH={
 'motion/bridge': '_script_for _request _rebind _setting_changed _refresh',
 'motion/actors':'display move_for_scene _supported configure rebind',
 'motion/actors/slot':'request _init _prepare _frame _attach_crown _commit _register_face',
 'motion/actors/drawing':'setup _face_region',
 'motion/actors/poses':'resolve pair',
 'motion/actors/body':'_init _bind _bind_stream',
 'motion/actors/sheet':'_init _bind _bind_hair _bind_silk',
 'motion/actors/asuka/face':'setup',
 'motion/actors/asuka/contours':'bake',
 'motion/faces/face':'_bind_joins _bind_eyes _bind_original _bind_story_eyes bind _profile _bind_open_pen',
 'motion/faces/companion':'*',
 'motion/faces/speech':'*',
 'motion/identity':'resolve _describe _read _cached by_id profile _chapter',
 'motion/asset_io':'_block _ready_table _upload _texture small _descriptor region',
 'motion/events':'_available _prepare _mount',
 'motion/voice':'_load_data',
 'formal/portrait_reuse':'_join _compose _read _cut display',
 'formal/unified_picture_store':'_composition_source _single _composed texture_for _texture_for _verified _locate_object',
 'formal/presentation_catalog':'_shared_portrait texture picture_selection restore_product_actor _load_audio_aliases',
 'formal/ot_approx_stage_host':'*',
 'formal/ot_approx_transition_adapter':'*',
 'formal/ot_approx_scene_catalog':'*',
 'formal/session':'_prepare _prepare_shared_data _load_target_scene _prepare_cleared_chapters _prepare_full_scripts',
 'formal/presentation':'_start_sound _start_voice _play_line _show_portrait _prepare_line',
 'fast/art':'decode _decode _leaf _join',
}
def instrument(tag):
    pk,h,src=pck()
    full=pk.parse((GAME/PCK).read_bytes())
    w={k for group in load(QA/'assembly.json')['witness'].values()for k in group['members']}
    part={'fast/qa_meter.gd':b'''extends RefCounted
static var points:=PackedInt64Array()
static var on:=false

static func mark(id:int)->void:
    if on and Thread.is_main_thread() and points.size()<2500000:
        points.append((id<<40)|Time.get_ticks_usec())
'''.replace(b'    ',b'\t')}
    items=[]
    for name,names in PATCH.items():
        path=name+'.gd'
        if path not in full or path in w:continue
        include=names.split()
        kept=[]
        flag=False
        for number,line in enumerate(full[path].decode().splitlines(),1):
            matched=re.match(r'^(?:static )?func (\w+)\(',line)
            if matched:
                fn=matched[1]
                flag=fn in include or names=='*'
            elif line and not line[0].isspace():flag=False
            if flag and re.match(r'^\t(?:var |if |return\b|for |while |await |[A-Za-z_]\w*(?:\.|\(| =))',line) and (not kept or not kept[-1].endswith('\\')):
                kept.append('\tpreload("res://fast/qa_meter.gd").mark('+str(len(items))+')')
                items.append([name,fn,number,line.strip()[:120]])
            kept.append(line)
        if any('qa_meter' in s for s in kept):
            part[path]=('\n'.join(kept)+'\n').encode()
    out=QA/(tag+'.qa.pck')
    safe_write(out,pk.encode(h,part))
    save_json(QA/(tag+'.points.json'),items)
    t=read_old('after01')
    t=edit(t,'\tdata.perf=preload("res://formal/portrait_reuse.gd").profile()','''	qm.on=false
	var meter:=FileAccess.open(folder.path_join("marks.bin"),FileAccess.WRITE)
	meter.store_buffer(qm.points.to_byte_array())
	meter.close()
	data.marks=qm.points.size()''')
    t=edit(t,'\tRenderingServer.frame_post_draw.connect(trace)','''	var qm=load("res://fast/qa_meter.gd")
	qm.on=true
	RenderingServer.frame_post_draw.connect(trace)''')
    t=identity(t,False,out)
    for k in ['formal/presentation.gd','formal/portrait_reuse.gd','formal/unified_picture_store.gd']:
        if k in part:
            t=edit(t,sha(full[k]),sha(part[k]))
    return t

def parse(tag,mode='ot'):
    root=QA/'windows'/tag/mode
    data=load(root/'result.json')
    items=load(QA/(tag+'.points.json'))
    marks=[]
    for (packet,) in struct.iter_unpack('<Q',(root/'marks.bin').read_bytes()):
        marks.append((packet&((1<<40)-1),items[packet>>40]))
    return data,marks
def detail(tag,mode='ot',idx=0):
    data,marks=parse(tag,mode)
    draws=[a for v in data['visits'].values() for a in v['draws']]
    f,after,dt,step,*_=sorted(draws,key=lambda r:-r[2])[idx]
    rows=[(t,line) for t,line in marks if after-dt<=t<after]
    print(len(marks),len(rows),'frame',f,step,dt)
    hits=[]
    for (a,line),(b,n) in zip([(after-dt,['','-1',0,'begin'])]+rows,rows+[(after,['','-1',0,'end'])]):
        if b-a>=900:
            hits.append((a-after+dt,b-a,line[0].split('/')[-1],line[1],line[2],line[3][:42],n[1]))
    for item in sorted(sorted(hits,key=lambda x:-x[1])[:18]):print(*item)
if __name__=='__main__':
    tag=sys.argv[1]
    mode=sys.argv[2] if len(sys.argv)>2 else 'ot'
    if not (QA/'windows'/tag/mode).exists():
        t=instrument(tag)
        run_case(tag,mode,t.encode(),320)
    detail(tag,mode,int(sys.argv[3]) if len(sys.argv)>3 else 0)
