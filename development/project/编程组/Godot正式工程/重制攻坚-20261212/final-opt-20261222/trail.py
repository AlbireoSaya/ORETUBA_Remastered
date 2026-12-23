"""Reuse already interned, unchanged subtrees of the current navigation pool.
No change to block encoding, original insertion order, IDs or replay schema.
"""
from overlay import edit,read

def install(src,new):
    k='formal/navigation_history.gd'
    t=new.get(k,src[k]).decode()
    for name in ('runtime','presentation'):
        t=edit(t,name+'[field] = _parts.intern(value)',name+'[field] = _parts.intern_field("'+name+'."+field,value)')
    new[k]=t.encode()
    k='formal/navigation_parts.gd'
    t=new.get(k,src[k]).decode().replace('\r\n','\n')
    t=edit(t,'func intern(value: Variant) -> int:',read('trail.gdpart')+'\n\nfunc intern(value: Variant, branch:StringName=&"") -> int:')
    t=edit(t,'\t\t\tstored[key] = intern(child)','''			if branch==&"stage" and key is String and key=="ot_approx_stage":
				stored[key]=intern(child,&"approx")
			elif branch==&"approx" and key is String and key=="dynamic_selector":
				stored[key]=_recent_id(&"selector",child)
			else:
				stored[key]=intern(child)''')
    t=edit(t,'\tvar sealed_match := _prefix.find_interned(fingerprint, record)\n\tif sealed_match >= 0:\n\t\treturn sealed_match',
             '''	if not _prefix.intern_index.is_empty():
		var sealed_match := _prefix.find_interned(fingerprint, record)
		if sealed_match >= 0:
			return sealed_match''')
    new[k]=t.encode()
