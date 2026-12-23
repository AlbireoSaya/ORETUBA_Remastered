"""First chapter configuration. Keep the same checks both on and off the pool."""
from overlay import edit,read
from drawers import segment

def configure(t):
    t=edit(t,'''	if not _prepare_shared_data() or not _flow.load_catalog(DataPaths.flow_dir()):''','''	var first:=preload("res://fast/entrance.gd").new()
	var shared:=_prepare_shared_data()
	if shared:first.start(DataPaths.root(),_execution_index,_digest)
	var parallel:=shared and first.start_flow(_flow,DataPaths.flow_dir())
	var warmed:Object
	if parallel:
		# The full controller only binds the live flow object here. All
		# load_scene calls and mutable reader cursors stay on this thread.
		warmed=_load_host(OT_HOST_PATH,pending)
	var catalog_ok:=shared and ((parallel and first.publish_flow(_flow)) or _flow.load_catalog(DataPaths.flow_dir()))
	first.collect()
	if not catalog_ok:''')
    t=edit(t,'\tvar full_ot_host := _load_host(OT_HOST_PATH, pending)','''	var full_ot_host:=warmed if is_instance_valid(warmed) else _load_host(OT_HOST_PATH,pending)
	if is_instance_valid(warmed):preload("res://fast/entrance.gd").stats.warm_hosts+=1''')
    parts=[('_otr_state_writes','root, _execution_index'),('_otr_aya06','root, _digest'),
           ('_pre_r17_cues','root.path_join("pre-ot-r17"), _execution_index'),
           ('_otr_chapter_donor','root, _digest'),('_ota_eye','root'),('_otr_visual_live','root, _digest')]
    for n,(key,args) in enumerate(parts):
        var=f'controller_{n}'
        if key=='_ota_eye':
            t=edit(t,'\t\t_ota_eye_configured = _ota_eye.configure(root)',f'''		var {var}:=first.take({n},_ota_eye)
		if {var}!=null:_ota_eye={var}
		_ota_eye_configured = {var}!=null or _ota_eye.configure(root)''')
        else:
            t=edit(t,f'\tif not {key}.configure({args}):',f'''	var {var}:=first.take({n},{key})
	if {var}!=null:
		{key}={var}
	elif not {key}.configure({args}):''')
    return t

def sources(t):
    # Repeated site IDs use a single authenticated file image within this
    # call. Each row still checks its exact donor digest and expression span.
    t=edit(t,' var pins:Dictionary={}',' var pins:Dictionary={}\n var verified:Dictionary={}')
    t=edit(t,'''  if not FastArchive.file_exists(src)or FastArchive.get_sha256(src)!=r.source_sha256:return _bad("otr_state_capability_donor_missing")
  var raw:=FastArchive.get_file_as_bytes(src);var s:Dictionary=r.origin_site;''','''  if not verified.has(src):
   if not FastArchive.file_exists(src):return _bad("otr_state_capability_donor_missing")
   var packet:=FastArchive.get_file_as_bytes(src)
   if packet.is_empty():return _bad("otr_state_capability_donor_missing")
   verified[src]=[FastArchive.Data.sha(packet),packet]
  if verified[src][0]!=r.source_sha256:return _bad("otr_state_capability_donor_missing")
  var raw:PackedByteArray=verified[src][1];var s:Dictionary=r.origin_site;''')
    return t

def install(src,new):
    flow='formal/vendor/flow_navigation.gd'
    source=new.get(flow,src[flow]).decode()
    new[flow]=edit(source,'\t_nodes = nodes\n\t_edges = edges','''	return _install_directory(nodes,edges,views,closure,tokens)


func _install_directory(nodes:Dictionary,edges:Dictionary,views:Dictionary,closure:Dictionary,tokens:Dictionary)->bool:
	_nodes = nodes
	_edges = edges''').encode()
    new['fast/entrance.gd']=read('fast/entrance.gd').encode()
    for name,patch in [('session',configure),('otr_state_write_caps',sources)]:
        k='formal/'+name+'.gd'
        new[k]=patch(new.get(k,src[k]).decode()).encode()
    for name in ['ot_approx_scene_catalog','session_cue_catalog']:
        k='formal/'+name+'.gd'
        t=new[k].decode()
        h='static func '+('sha256' if 'approx' in name else 'digest')+'(bytes: PackedByteArray) -> String:'
        new[k]=edit(t,h,h+'\n\tif bytes.size()>=512:return FastIntegrity.digest(bytes)').encode()
    k='formal/ot_cg_write_capabilities.gd'
    t=edit(new[k].decode(),'''	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(bytes)
	return hash.finish().hex_encode() == VERIFIED_TABLE_SHA256''','''	return FastIntegrity.digest(bytes)==VERIFIED_TABLE_SHA256''')
    new[k]=t.encode()
    k='formal/ot_lighting_write_capabilities.gd'
    new[k]=edit(new[k].decode(),'''   var hash := HashingContext.new()
   hash.start(HashingContext.HASH_SHA256)
   hash.update(bytes)
   fixed_anchors = hash.finish().hex_encode() == VERIFIED_TABLE_SHA256''','''   fixed_anchors = FastIntegrity.digest(bytes)==VERIFIED_TABLE_SHA256''').encode()
