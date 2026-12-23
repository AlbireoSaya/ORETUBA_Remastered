extends RefCounted
## One committed rig per slot. Topology and UVs stay on the device while
## positions change on the model's original clock.
var shape:ArrayMesh
var count:=0


func attach(points:PackedVector2Array,uv:PackedVector2Array,indices:PackedInt32Array)->bool:
	count=points.size()
	if count<3 or count>65535 or uv.size()!=count or indices.is_empty() or indices.size()%3!=0:return false
	var arrays:=[]
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX]=points
	arrays[Mesh.ARRAY_TEX_UV]=uv
	arrays[Mesh.ARRAY_INDEX]=indices
	var seed:=ArrayMesh.new()
	seed.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,arrays,[],{},Mesh.ARRAY_FLAG_USE_DYNAMIC_UPDATE)
	if seed.get_surface_count()!=1:return false
	var format:=seed.surface_get_format(0)
	if (format & Mesh.ARRAY_FLAG_USE_2D_VERTICES)==0 or (format & Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES)!=0:return false
	if RenderingServer.mesh_surface_get_format_vertex_stride(format,count)!=8 or RenderingServer.mesh_surface_get_format_offset(format,count,Mesh.ARRAY_VERTEX)!=0:return false
	# The conservative margin also covers tilted hair and sleeves. Slot
	# placement, clipping and body bounds still use the original canvas.
	seed.custom_aabb=seed.get_aabb().grow(128.0)
	shape=seed
	return true


func move(points:PackedVector2Array)->bool:
	if shape==null or points.size()!=count:return false
	shape.surface_update_vertex_region(0,0,points.to_byte_array())
	return true


func submit(item:RID,texture:RID)->void:
	RenderingServer.canvas_item_add_mesh(item,shape.get_rid(),Transform2D.IDENTITY,Color.WHITE,texture)
