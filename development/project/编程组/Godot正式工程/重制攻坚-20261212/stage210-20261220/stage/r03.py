"""Retire the exact obsolete pending preview after installing a native page."""
from r02 import *
def r03(base):
    delta=r02(base)
    name='formal/presentation.gd'
    code=delta[name].decode()
    old='\t# Missing bindings keep the original, already playable view.'
    new='''\t# The old chapter preview may still hold its unshown KUR01H back page
\t# with retired compound files. A settled native page retires this exact
\t# pending projection. Never replace live shake, crossfade or opening state.
\tvar chapter: Dictionary = stage.get("chapter01",{})
\tvar pending: Dictionary = chapter.get("pending",{})
\tif not pending.is_empty():
\t\tvar held: Dictionary = pending.get("layers",{})
\t\tvar phantom: Dictionary = held.get("0",{})
\t\tvar files: Dictionary = phantom.get("asset",{}).get("files",{})
\t\tif chapter.has("opening") or chapter.get("phase") != 0 \\
\t\t\t\tor not chapter.get("transition",{}).is_empty() or not chapter.get("prior",{}).is_empty() \\
\t\t\t\tor not chapter.get("quake",{}).is_empty() or pending.get("background") != bg \\
\t\t\t\tor held.size() != 1 or not _bridge_coords(phantom.get("rect"),[171,19,459,581]) \\
\t\t\t\tor not _bridge_coords(phantom.get("canvas"),[800,600]) \\
\t\t\t\tor files.get("base") != "res://media/2f/2f15d8461973367215d5c2dea86785d21d3d204ae2a4320e3803d70fefefacd3.png" \\
\t\t\t\tor files.get("patch") != "res://media/08/080fe4037c6333ae2f086ddc637d3ae6fd25303d434dbe937dedd6b7cd289e3b.png":
\t\t\treturn value
\t\trestored["chapter01"] = chapter.merged({"pending":{}},true)
'''+old
    delta[name]=patch(code,old,new).encode()
    return delta
if __name__=='__main__':emit(r03(files()),'r03')
