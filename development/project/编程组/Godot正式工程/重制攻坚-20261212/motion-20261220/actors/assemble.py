"""Compose the small actor overlay from the admitted motion rig and the installed stage.
Run from the workspace using -B -X utf8. No assets, editor or game processes."""
from pathlib import Path
import os, sys, hashlib, json, re, difflib
A = Path(__file__).resolve().parent
F = A.parent
W = F.parents[3]
ROOT = W.parents[1]
I = ROOT / '临时/Wingless-FullMotion-20261219/formal'
B = I / 'base/project'
D = I / 'actors'
S = W / 'UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01'
U = S / '全量制作/speech'
AA = S / 'project/motion/actors'
UA = U / 'project/motion/actors'
assert str(A).lower().startswith('x:\\') and (B/'formal/presentation_stage.gd').exists()
files = {}
sources = {}
def digest(x):
    return hashlib.sha256(x).hexdigest()
def read(p):
    b = p.read_bytes()
    sources[p.relative_to(ROOT).as_posix()] = digest(b)
    return b.decode('utf8')
def put(name, data):
    if name in files: raise ValueError(name)
    files[name] = data.encode('utf8')
def sub(s,a,b,n=1):
    if s.count(a)!=n: raise ValueError((s.count(a),a[:150]))
    return s.replace(a,b)
def span(s,start,end,new):
    i=s.index(start)
    return s[:i]+new+s[s.index(end,i+len(start)):]
def plug(name):
    return read(A/'parts'/name)
def face():
    eyes=UA.parent/'faces'
    for name in ['joins.json','lids.json','speech.json','portrait.gdshader','eyes.gdshaderinc','speech.gdshaderinc']:
        put('motion/faces/'+name, read(eyes/name))
    for name in ['contours.gd','portrait.gdshader']:
        put('motion/actors/asuka/'+name, read(S/'project/actor/face'/name))
    special=read(S/'project/actor/face/face.gd').replace('res://actor/face/','res://motion/actors/asuka/')
    special=sub(special,'func setup(pose_index: int) -> void:', 'const IO := preload("res://motion/asset_io.gd")\n\n\nfunc setup(pose_index: int) -> bool:')
    special=sub(special,'pictures.append(load(path) as Texture2D)','var piece := IO.small(path)\n\t\tif not piece:\n\t\t\treturn false\n\t\tpictures.append(piece)')
    special=sub(special,'\n\tapply_frame({})','\n\tapply_frame({})\n\treturn true')
    put('motion/actors/asuka/face.gd',special)
    f=read(eyes/'face.gd').replace('res://actor/face/face.gd','res://motion/actors/asuka/face.gd')
    f=sub(f,'const Portrait :=','const IO := preload("res://motion/asset_io.gd")\nconst Portrait :=')
    f=sub(f,'\t_original.call("setup",0)','\tif not _original.call("setup",0):\n\t\t_original.free()\n\t\t_original = null\n\t\treturn false')
    f=sub(f,'if reg.x > 0.0 and _blink_eyes == 2 and texture_size == native and ResourceLoader.exists(SHUT) and ResourceLoader.exists(FRINGE):','var use_asuka := reg.x > 0.0 and _blink_eyes == 2 and texture_size == native\n\tvar shut: Texture2D = IO.small(SHUT) if use_asuka else null\n\tvar fringe: Texture2D = IO.small(FRINGE) if use_asuka else null\n\tif shut and fringe:')
    f=f.replace('load(SHUT)','shut').replace('load(FRINGE)','fringe')
    put('motion/faces/face.gd',f)
    comp=read(eyes/'companion.gd')
    comp=sub(comp,'const Components := preload("res://motion/actors/components.gd")','const Identity := preload("res://motion/identity.gd")')
    comp=sub(comp,'const CATALOG := "res://motion/catalog/index.json"\n','')
    comp=sub(comp,'static var _rows := {}\n','')
    comp=span(comp,'\tif not FileAccess.file_exists(PAIRS)','static func fringe','''\tif not FileAccess.file_exists(PAIRS):
\t\treturn
\tvar records: Variant = JSON.parse_string(FileAccess.get_file_as_string(PAIRS))
\tif records is Dictionary:
\t\t_pairs = records


static func row(id: String) -> Dictionary:
\tvar result := Identity.by_id(id)
\tif not result.get("eligible",false) or result.get("size",[]).size() != 2:
\t\treturn {}
\treturn result


''')
    comp=span(comp,'\tif pair.size() != 6 or not _rows.has(id)','\tif source.actor_id','''\tif pair.size() != 6:
\t\treturn ""
\tvar source := row(id)
\tvar other := row(str(pair[0]))
\tif source.is_empty() or other.is_empty():
\t\treturn ""
''')
    comp=span(comp,'\tif pair.size() != 6 or pair[0] != ref','\tif peer == ref','''\tif pair.size() != 6 or pair[0] != ref:
\t\treturn ""
\tvar src := row(id)
\tvar companion := row(ref)
\tvar cover := row(peer)
\tif src.is_empty() or companion.is_empty() or cover.is_empty():
\t\treturn ""
''')
    for text,key,img in [('\tvar art := Components.compose','other','art'),('\tvar source := IO.image','cover','source')]:
        comp=span(comp,text,'\tvar box := Rect2i','')
        comp=sub(comp,img+'.get_size()',f'Vector2i({key}["size"][0],{key}["size"][1])')
        i=comp.index(f'ImageTexture.create_from_image({img}.get_region(box))')
        j=comp.rindex('\n',0,i)+1
        comp=comp[:j]+f'\tvar {img} := IO.region({key},box)\n\tif not {img} or {img}.get_size() != box.size:\n\t\treturn ""\n'+comp[j:]
        comp=comp.replace(img+'.get_region(box)',img)
    put('motion/faces/companion.gd',comp)
    speech=read(eyes/'speech.gd')
    speech=sub(speech,'const Parts := preload("res://motion/actors/components.gd")\n','')
    speech=re.sub(r'Companion\._rows\.get\((\w+),\{\}\)',r'Companion.row(\1)',speech)
    speech=span(speech,'\tvar art := Parts.compose','\tvar origin :=','')
    speech=sub(speech,'art.get_size()','Vector2i(item["size"][0],item["size"][1])')
    speech=sub(speech,'\tvar depth: Array = row.get("depth",[])','\tvar art := IO.region(item,box)\n\tif not art or art.get_size() != box.size:\n\t\treturn ""\n\tvar depth: Array = row.get("depth",[])')
    speech=sub(speech,'art.get_region(box)','art')
    put('motion/faces/speech.gd',speech)

def rig():
    def support(text):
        return text.replace('res://actor/rig/sheet.gd','res://motion/actors/sheet.gd').replace(
            'res://motion.gd','res://motion/actors/pulse.gd')
    for dest,p in [('pulse.gd',S/'project/motion.gd'),('sheet.gd',S/'project/actor/rig/sheet.gd'),
                   ('body.gd',AA/'body.gd'),('mapped.gd',AA/'mapped.gd')]:
        put('motion/actors/'+dest,support(read(p)))
    drawing=read(AA/'drawing.gd')
    drawing=plug('drawing.gdpart')+'\n\n'+drawing[drawing.index('func _face_region'):drawing.index('func present(')].rstrip()+'\n'
    put('motion/actors/drawing.gd',drawing)
    slot=support(read(UA/'slot.gd'))
    assert digest((UA/'slot.gd').read_bytes())=='8e4ce490c1826a1590b262e7b629509467d23ded9712f22a6ece742ac31f8ee9'
    slot=sub(slot,'const Art :=','const Identity := preload("res://motion/identity.gd")\nconst Art :=')
    slot=sub(slot,'\t_paint.set_shader_parameter(&"previous_face", null)','\t_paint.set_shader_parameter(&"previous_face", null)\n\t_paint.set_shader_parameter(&"previous_live", null)')
    slot=span(slot,'\t\tvar donor := Art.image','\t\tvar tip := Sprite2D','''\t\tvar row := Identity.by_id(id)
\t\tif not row.get("eligible",false) or row.get("sha256","") != digest:
\t\t\treturn false
\t\tvar donor := Art.region(row,bounds)
\t\tif not donor or donor.get_size() != bounds.size:
\t\t\treturn false
''')
    slot=sub(slot,'donor.get_region(bounds)','donor')
    slot=sub(slot,'tip.show_behind_parent = true','tip.show_behind_parent = true\n\t\ttip.material = _clip_material')
    slot=sub(slot,'item.setup(row, data, prepared.get("image"))','item.setup(row, data, prepared.get("source"))')
    slot=sub(slot,'position = anchor - _shown.pivot * _shown.zoom\n\tscale = Vector2.ONE * _shown.zoom\n\t_paint.set_shader_parameter(&"portrait", _shown.get_texture())','''_update_layout()
\t_paint.set_shader_parameter(&"portrait", _shown.base)
\t_paint.set_shader_parameter(&"moving_face", _shown.get_texture() if _shown.facial else null)
\t_paint.set_shader_parameter(&"moving_roi", _shown.roi)
\t_paint.set_shader_parameter(&"mapped", _shown.composed)''')
    slot=sub(slot,'_paint.set_shader_parameter(&"previous_face", _prior.get_texture())','''_paint.set_shader_parameter(&"previous_face", _prior.base)
\t_paint.set_shader_parameter(&"previous_live", _prior.get_texture() if _prior.facial else null)
\t_paint.set_shader_parameter(&"previous_roi", _prior.roi)
\t_paint.set_shader_parameter(&"prior_mapped", _prior.composed)''')
    slot=sub(slot,'var portrait := _shown.get_texture()','var portrait := _shown.base')
    # Formal playback has no demo seeks, debug display, manual blinks or original-view keys.
    slot=span(slot,'\tif _rig:\n\t\tvar cells: Vector2','\tif expression and _registered','')
    slot=span(slot,'func advance(delta: float, state: Dictionary)','\tif _next:\n\t\t_wait = maxf','''func advance(delta: float, mouth: float, speech: float) -> void:
\t_motion.clock += delta
\t_sample(_motion.clock,delta,mouth,speech)
''')
    slot=sub(slot,'\t_paint.set_shader_parameter(&"wire", _wire and not _original and _rig != null)\n','')
    slot=sub(slot,'\t\t"wire": _wire and dynamic, "original": _original,\n','')
    slot=slot.replace('var _wire := false\n','').replace('true, _wire)','true, false)')
    slot=slot.replace('var _original := false','const _original := false')
    slot=slot.rstrip()+'\n\n\n'+plug('slot.gdpart')
    files['motion/actors/pulse.gd']=plug('pulse.gd').encode()
    slot=span(slot,'\t_motion.reset()','func _init()','\t_motion.clock = phase\n\n\n')
    slot=slot.replace('_motion.sample(t, delta, true, false)','_motion.sample(t, delta)')
    slot=slot.replace('const _original := false\n','').replace('not _original and ','').replace(' and not _original','')
    slot=sub(slot,'_shown.present(_last, _original)','_shown.present(_last)')
    slot=sub(slot,'\t\tif not _original:\n\t\t\t_prior.present(_last, false)','\t\t_prior.present(_last)')
    slot=slot.replace('1.0 if _original else smoothstep','smoothstep').replace('smoothstep(0.0, CHANGE, _age) if not _original else 1.0','smoothstep(0.0, CHANGE, _age)')
    slot=span(slot,'\tif _original or not _rig:', 'RenderingServer.canvas_item_add_triangle_array','\t')
    slot=slot.replace('\t\t\t_rig.points, PackedColorArray','\t\t_rig.points, PackedColorArray').replace('\t\t\tPackedInt32Array(), PackedFloat32Array()','\t\tPackedInt32Array(), PackedFloat32Array()')
    put('motion/actors/slot.gd',slot)
    shader=read(UA/'display.gdshader')
    shader=span(shader,'uniform bool wire','\t// The old facial',plug('pixel.gdshaderpart'))
    shader=sub(shader,'vec4 before = texture(previous_face, prior);','vec4 before = paint_at(previous_face,previous_live,previous_roi,prior_mapped,prior);')
    shader=shader[:shader.index('\tif (wire)')]
    clip=read(B/'formal/presentation_stage.gd')
    shade=clip[clip.index('\t\tvec3 q = floor('):clip.index('\t\tCOLOR = vec4(clamp(q,')]
    shader+='''\tif (pc_color_word != 0 && ink.a > 0.0) {
\t\tvec4 pixel = vec4(ink.rgb / ink.a, ink.a);
'''+shade+'''\t\tink.rgb = clamp(q,vec3(0.0),vec3(255.0)) * (ink.a/255.0);
\t}
\tif (ink.a > 0.0 && (vita_gray != 0.0 || any(notEqual(vita_gamma,vec3(1.0))))) {
\t\tvec3 c = ink.rgb * draw_tint.rgb / ink.a;
\t\tc = mix(c,vec3(dot(c,vec3(0.299,0.587,0.114))),vita_gray);
\t\tCOLOR = vec4(pow(max(c,vec3(0.00001)),vita_gamma)*ink.a,ink.a)*draw_tint.a;
\t} else {
\t\tCOLOR = vec4(ink.rgb*draw_tint.rgb,ink.a)*draw_tint.a;
\t}
}
'''
    put('motion/actors/display.gdshader',shader)

def native():
    # Share the existing eye library with event CGs. Only the actor shader includes
    # the explicit address conversion. Events see the unchanged sampling branch.
    for item in ['eyes.gdshaderinc','speech.gdshaderinc']:
        path='motion/faces/'+item
        text=files[path].decode()
        text=text.replace('texture(src,','story_read(src,')
        if item=='eyes.gdshaderinc':
            text='''#ifndef WINGS_NATIVE_PORTRAIT
vec4 story_read(sampler2D data_source,vec2 at) { return texture(data_source,at); }
#endif
'''+text
        files[path]=text.encode()
    path='motion/faces/portrait.gdshader'
    text=files[path].decode()
    text=sub(text,'#include "res://motion/faces/eyes.gdshaderinc"','#define WINGS_NATIVE_PORTRAIT\n'+plug('remap.gdshaderpart')+'#include "res://motion/faces/eyes.gdshaderinc"')
    text=sub(text,'texture(TEXTURE,UV)','story_read(TEXTURE,UV)')
    files[path]=text.encode()
    path='motion/actors/body.gd'
    text=files[path].decode()
    text=sub(text,'\t_cols = clampi','\tif body.has("formal_rect"):\n\t\t_rect = body.formal_rect\n\t_cols = clampi')
    files[path]=text.encode()
    path='motion/actors/slot.gd'
    text=files[path].decode()
    text=sub(text,'if item.id in BACK or item.id in CHIN:', 'if (item.id in BACK or item.id in CHIN) and not item.body.has("formal_rect"):')
    text=sub(text,'_paint.set_shader_parameter(&"mapped", _shown.composed)','_paint.set_shader_parameter(&"mapped", _shown.composed)\n\t_paint.set_shader_parameter(&"body_map", _shown.mapping)\n\t_paint.set_shader_parameter(&"ink_limit", _shown.texture_clip)')
    text=sub(text,'_paint.set_shader_parameter(&"prior_mapped", _prior.composed)','_paint.set_shader_parameter(&"prior_mapped", _prior.composed)\n\t_paint.set_shader_parameter(&"prior_map", _prior.mapping)\n\t_paint.set_shader_parameter(&"prior_limit", _prior.texture_clip)')
    files[path]=text.encode()
    path='motion/actors/display.gdshader'
    files[path]=files[path].replace(b'previous_roi,prior_mapped,prior',b'previous_roi,prior_mapped,prior_map,prior_limit,prior')

HOOK='const PortraitHooks := preload("res://motion/actors/hooks.gd")\n'
BRIDGE='const StoryEvents := preload("res://motion/events/hooks.gd")\n'
def mount(name,bridge=False):
    source=read(B/name)
    return source[:source.index('\n')+1]+HOOK+(BRIDGE if bridge else '')+source[source.index('\n')+1:]
def stages():
    name='formal/presentation_stage.gd'
    s=mount(name,True)
    s=sub(s,'\t_background.texture = texture\n','\t_event_target(_background)\n\t_background.texture = texture\n')
    s=sub(s,'\t\t_ot_approx_host.background_relaid()\n','\t\t_ot_approx_host.background_relaid()\n\t_event_target(_background,asset,args)\n')
    s=sub(s,'\t_background.texture = null\n','\t_event_target(_background)\n\t_background.texture = null\n')
    s=sub(s,'\t\t_sprite_nodes[key] = node\n\tnode.texture = texture','\t\t_sprite_nodes[key] = node\n\t_event_target(node)\n\tnode.texture = texture')
    s=sub(s,'\t_layout_sprite(key)\n\tvar duration :=','\t_layout_sprite(key)\n\t_actor_target(node,asset,key)\n\t_event_target(node,asset,args)\n\tvar duration :=')
    s=sub(s,'\tif node != null:\n\t\tnode.hide()\n\t\tnode.queue_free()\n\t_sprite_nodes.erase(key)','\tif node != null:\n\t\tPortraitHooks.drop(node)\n\t\t_event_target(node)\n\t\tnode.hide()\n\t\tnode.queue_free()\n\t_sprite_nodes.erase(key)')
    s+='''
func _event_target(node: TextureRect, asset: Dictionary = {}, args: Dictionary = {}) -> void:
\tStoryEvents.display(self,node,asset,args)


func _actor_target(node: TextureRect, asset: Dictionary, key: String) -> void:
\tPortraitHooks.offer(self,node,asset,key,"stage",_canvas_clip_shader)
'''
    put(name,s)
    name='formal/otr_aya06_runtime.gd'
    s=read(B/name)
    s=sub(s,'\t\t\t_colored_actors[node] = actor_color\n\tif f.haze','\t\t\t_colored_actors[node] = actor_color\n\t\tstage._actor_target(node,entry.asset,key)\n\tif f.haze')
    put(name,s)
    name='formal/np_r10_presentation.gd'
    s=mount(name,True)
    s=sub(s,'\tpicture.show()\n\n\nfunc _metadata','\tpicture.show()\n\tif picture == _background_image:\n\t\t_event_background(row)\n\n\nfunc _metadata')
    s=sub(s,'func _capture_world() -> void:\n','func _capture_world() -> void:\n\t_event_background()\n')
    s=sub(s,'func _bind_wave() -> void:\n','func _bind_wave() -> void:\n\t_event_background()\n')
    s=sub(s,'\t_ctrl_held.clear()\n\t_background_image.texture = null','\t_ctrl_held.clear()\n\t_event_background()\n\t_background_image.texture = null')
    s=sub(s,'var retained := actor.duplicate() as TextureRect','var retained := PortraitHooks.still(actor) as TextureRect')
    s=sub(s,'\t_actors[key] = spec\n\treturn true','\t_actors[key] = spec\n\tPortraitHooks.offer(self,actor,row,key,"np")\n\treturn true')
    s=sub(s,'\t\t_layers.remove_child(actor)','\t\tPortraitHooks.drop(actor)\n\t\t_layers.remove_child(actor)')
    s+='''
func _event_background(row: Dictionary = {}) -> void:
\tStoryEvents.display(self,_background_image,row,{})
'''
    put(name,s)
    name='formal/ota_original_stage.gd'
    s=mount(name,True)
    s=sub(s,'\tbg.texture = cockpit if','\t_event_page(index)\n\tbg.texture = cockpit if')
    s=sub(s,'\t_background_cross.paint(self, index)\n\t_paint_rows(index)\n\n\nfunc _paint_rows','\t_background_cross.paint(self, index)\n\t_paint_rows(index)\n\tif index == _front and _job.is_empty() and page.effects.is_empty():\n\t\t_event_page(index,true)\n\n\nfunc _paint_rows')
    s=sub(s,'\t_present_phase()\n\n\nfunc _present_phase','\t_present_phase()\n\tfor index in 2:\n\t\t_event_page(index,index == _front and _job.is_empty() and _pages[index].effects.is_empty())\n\t\t_actor_page(index)\n\n\nfunc _present_phase')
    s=sub(s,'\t\t\t_cast[index].remove_child(retired)','\t\t\tPortraitHooks.drop(retired)\n\t\t\t_cast[index].remove_child(retired)')
    s=sub(s,'\t\tif image == null:\n\t\t\tcontinue\n\t\tvar rect: Array = row.get','\t\tif image == null:\n\t\t\tPortraitHooks.drop(node,false)\n\t\t\tcontinue\n\t\tvar rect: Array = row.get')
    s=sub(s,'\t\tStageOps.paint_actor_tone(node, _pages[index].rows.get(key, {}))','\t\tStageOps.paint_actor_tone(node, _pages[index].rows.get(key, {}))\n\t\t_actor_row(index,key,node,asset,raw_row)')
    s+='''
func _event_page(index: int, show_event := false) -> void:
\tStoryEvents.display(_stage,_backgrounds[index],_pages[index].background if show_event else {},{})


func _actor_page(index: int) -> void:
\tvar displayed := Foreground.draw_rows(_pages[index].rows)
\tfor key: String in _actor_nodes[index]:
\t\tvar raw: Dictionary = _pages[index].rows.get(key,{})
\t\t_actor_row(index,key,_actor_nodes[index][key],displayed.get(key,{}).get("asset",{}),raw)


func _actor_row(index: int, key: String, node: TextureRect, asset: Dictionary, raw: Dictionary) -> void:
\tif index == _front and _job.is_empty() and not raw.has(ActorAmbient.AMBIENT_STYLE) \\
\t\t\tand not raw.has("actor_blur_radius") and raw.get("actor_tone",{}).is_empty():
\t\tPortraitHooks.offer(_stage,node,asset,"%d/%s" % [index,key],"ota",null,_surface)
\telse:
\t\tPortraitHooks.drop(node,false)
'''
    put(name,s)
    name='formal/otv_character_stage.gd'
    s=mount(name)
    s=sub(s,'     "use_id":item.child.pose_binding.use_id,"fingerprint":item.fingerprint}\n','''     "use_id":item.child.pose_binding.use_id,"fingerprint":item.fingerprint}
    if not staged:_bind_story(table[key],row,_admission.scene)
''')
    s=sub(s,'  if n.get_parent()!=null:n.get_parent().remove_child(n)','  PortraitHooks.drop(n)\n  if n.get_parent()!=null:n.get_parent().remove_child(n)')
    s=sub(s,'func _pose_selection(b:Dictionary,row:Dictionary,scene:String)->Dictionary:\n','func _story_request(b:Dictionary,row:Dictionary,scene:String)->Dictionary:\n')
    s=sub(s,' return _catalog.picture_selection(request,_pose_context(b))',''' return request
func _pose_selection(b:Dictionary,row:Dictionary,scene:String)->Dictionary:
 var request:=_story_request(b,row,scene)
 if request.is_empty():return {}
 return _catalog.picture_selection(request,_pose_context(b))''')
    s=sub(s,' c.a*=float(a.fade_gain);n.modulate=c\n',''' c.a*=float(a.fade_gain);n.modulate=c
 if not a.staged and a.has("saved_origin") and not n.has_meta(PortraitHooks.META):
  var pin:Dictionary=_pins.get(a.saved_origin.id,{})
  if not pin.is_empty() and pin.scene==a.saved_origin.scene:
   _bind_story(a,pin.row,pin.scene)
func _bind_story(a:Dictionary,row:Dictionary,scene:String):
 var request:=_story_request(a.binding,row,scene)
 var shade:Shader=a.node.material.shader if a.node.material is ShaderMaterial else null
 PortraitHooks.offer(self,a.node,request,str(a.actor_instance),"otv",shade)
''')
    s=sub(s,' for a:Dictionary in _actors.values():a.staged=false',' for a:Dictionary in _actors.values():\n  a.staged=false\n  _draw(a)')
    put(name,s)
    prelude=sorted(B.glob('prelude_stage*.gd'))
    assert len(prelude)==10
    for path in prelude:
        name=path.name
        s=mount(name)
        s=sub(s,'\t\tnode.remove_child(child)','\t\tPortraitHooks.drop(child)\n\t\tnode.remove_child(child)')
        start=s.index('\t\tvar n:=_rect_node(a.texture,')
        stop=s.index('\n',s.index('\t\tnode.add_child(n)',start))
        s=s[:stop]+'''
\t\tif a.has("source_bookmark_picture") and int(a.get("processing_word",0)) == 0:
\t\t\tvar slot_key := str(a.get("slot",pages[index].actors.find_key(a)))
\t\t\tPortraitHooks.offer(self,n,a,"%d/%s"%[index,slot_key],"prelude",null,displays[index])'''+s[stop:]
        put(name,s)

def compose():
    files.clear()
    sources.clear()
    face()
    rig()
    native()
    from safeguards import adapt
    adapt(files,sub,span,plug)
    stages()
    put('motion/actors.gd',plug('actors.gd'))
    put('motion/actors/hooks.gd',plug('hooks.gd'))
    return files
def parse_all(project):
    cache = D/'parse-cache'
    cache.mkdir(parents=True,exist_ok=True)
    for key in ['TMP','TEMP','TMPDIR','USERPROFILE','APPDATA','LOCALAPPDATA','HOME','XDG_CACHE_HOME']:
        os.environ[key]=str(cache)
    sys.path.insert(0,str(I.parent/'gateway/parser'))
    from gdtoolkit.parser import parser
    parser._cache_dirpath = str(cache)
    for name,data in project.items():
        if name.endswith('.gd'):
            try: parser.parse(data.decode())
            except Exception as err: raise RuntimeError(name) from err
def manifest():
    return (json.dumps({'project':{name:digest(data) for name,data in sorted(files.items())},
                       'sources':sources},ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
def main():
    compose()
    if '--parse' in sys.argv:
        parse_all(files)
    result={'project/'+name: data for name,data in files.items()}
    result['production.txt']=(''.join(n+'\n' for n in sorted(files))).encode()
    result['inputs.json']=manifest()
    if '--apply' in sys.argv:
        for name,data in result.items():
            path=A/name
            path.parent.mkdir(parents=True,exist_ok=True)
            if path.exists() and path.read_bytes()==data: continue
            path.write_bytes(data)
    for name,data in result.items():
        path=A/name
        if not path.exists() or path.read_bytes()!=data:
            raise ValueError('File mismatch: '+name)
    print('actors',len(files),'files',sum(map(len,files.values())),'bytes',digest(result['inputs.json']))
if __name__=='__main__':
    main()
