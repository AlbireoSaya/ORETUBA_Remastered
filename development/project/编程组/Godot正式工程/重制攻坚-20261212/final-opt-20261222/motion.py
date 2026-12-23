"""Portrait geometry and animation. Keep the scalar path available as fallback."""
from paths import *
from overlay import add,read,edit
from textwrap import indent

def install(src,new):
    skin(src,new)
    mapped(src,new)
    target='fast/pose.gd'
    new[target]=read(target).encode()
    new['fast/geometry.gd']=read('fast/geometry.gd').encode()
    for leaf in ['body','sheet']:
        k='motion/actors/'+leaf+'.gd'
        assert k not in new
        t=src[k].decode()
        t=add(t,'var _sampler:=preload("res://fast/pose.gd").new()\n')
        if leaf=='body':
            t=edit(t,'\tpoints = rest.duplicate()\n','\tpoints = rest.duplicate()\n\t_sampler.setup(self,false)\n')
            t=add(t,'const Geometry:=preload("res://fast/geometry.gd")\n')
            t=edit(t,'\tvar foot := ((xy(body.pivot)', '''	var key:=Geometry.identity(body)
	if Geometry.fill(self,key):
		points=rest.duplicate()
		_sampler.setup(self,false)
		return
	var foot := ((xy(body.pivot)''')
            t=edit(t,'\n\tpoints = rest.duplicate()\n','\n\tGeometry.remember(key,self)\n\tpoints = rest.duplicate()\n')
            t=edit(t,'\tfor i in rest.size():','''	var updated:=_sampler.sample(_neck,anchor,rot,wrist,breath,lean,elbow,0.0,neck,p.t,p.wind,p.hair,p.scarf)
	if updated.size()==rest.size():
		points=updated
		return
	for i in rest.size():''')
        else:
            t=edit(t,'\tpoints = rest.duplicate()\n\n\nstatic func _oval','\tpoints = rest.duplicate()\n\t_sampler.setup(self,true)\n\n\nstatic func _oval')
            i=t.index('\tpoints = rest.duplicate()',t.index('func sample('))
            j=t.index('\tvar wind :=',i)
            k0=t.index('\t_hair.wave(',j)
            k1=t.index('\tif not raised:',k0)
            t=t[:i]+t[j:k0]+'''	var updated:=_sampler.sample(NECK,anchor,rot,Vector2.ZERO,breath,lean,elbow,reaction,neck,t,wind,hair,silk)
	if updated.size()==rest.size():
		points=updated
	else:
'''+indent(t[i:j]+t[k0:k1],'\t')+t[k1:]
            begin=t.index('\tvar wrist :=',t.index('func sample('))
            end=t.index('\tfor j in _bent.size():',begin)
            wrist=t[begin:end]
            t=t[:begin]+t[end:]
            t=edit(t,'\tvar updated:=_sampler.sample(NECK,anchor,rot,Vector2.ZERO,breath,lean,elbow,reaction,neck,t,wind,hair,silk)',
                   wrist+'\tvar updated:=_sampler.sample(NECK,anchor,rot,wrist,breath,lean,elbow,reaction,neck,t,wind,hair,silk,raised,dropped)')
            t=edit(t,'\t\tpoints=updated\n\telse:', '\t\tpoints=updated\n\t\treturn\n\telse:')
        new[k]=t.encode()


def mapped(src,new):
    k='motion/actors/mapped.gd'
    t=add(new.get(k,src[k]).decode(),'''var _reference:=PackedByteArray()
var _padded:=PackedByteArray()
var _zoom:=PackedFloat64Array()
''')
    t=edit(t,'\tpoints.resize(_rest.size())','''	points.resize(_rest.size())
	if ClassDB.class_exists(&"WinglessRaster") and ClassDB.class_has_method(&"WinglessRaster",&"map_portrait"):
		_reference=_sheet.rest.to_byte_array()
		_padded=_rest.to_byte_array()
		_zoom.append(_ratio)''')
    t=edit(t,'\t_sheet.sample(p, raised)','''	_sheet.sample(p, raised)
	if not _zoom.is_empty():
		var bytes:Variant=ClassDB.class_call_static(&"WinglessRaster",&"map_portrait",_padded,_reference,_sheet.points.to_byte_array(),_zoom)
		if bytes is PackedByteArray and bytes.size()==_padded.size():
			points=bytes.to_vector2_array()
			return''')
    new[k]=t.encode()


def skin(src,new):
    k='fast/actor_mesh.gd'
    new[k]=read(k).encode()
    k='motion/actors/slot.gd'
    t=add(new.get(k,src[k]).decode(),'''const ResidentMesh:=preload("res://fast/actor_mesh.gd")
var _surface:ResidentMesh
var _keep_surface:=false
var _surface_dirty:=false
''')
    t=edit(t,'\t_rig = _prepared','''	# A different rig owns different topology. A new expression on
	# the same rig still needs its own texture and canvas command.
	if _rig!=_prepared:
		_surface=null
		_keep_surface=DisplayServer.get_name()=="Windows" and RenderingServer.get_current_rendering_method()=="gl_compatibility"
	_surface_dirty=true
	_rig = _prepared''')
    t=edit(t,'\tqueue_redraw()','''	if _surface!=null:
		if _surface.move(_rig.points):
			if not _surface_dirty:return
		else:
			_keep_surface=false
			_surface=null
	queue_redraw()''')
    t=edit(t,'\tvar portrait := _shown.base\n\tRenderingServer.canvas_item_add_triangle_array','''	var portrait := _shown.base
	_surface_dirty=false
	if _keep_surface and _surface==null:
		var surface:=ResidentMesh.new()
		if surface.attach(_rig.points,_rig.uv,_rig.indices):_surface=surface
		else:_keep_surface=false
	if _surface!=null:
		_surface.submit(get_canvas_item(),portrait.get_rid())
		return
	RenderingServer.canvas_item_add_triangle_array''')
    new[k]=t.encode()
