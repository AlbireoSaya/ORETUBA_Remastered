"""Paint the approved monochrome word on a restored physical front without a live transition."""
from r03 import *
def r04(base):
    delta=r03(base)
    name='formal/presentation_stage.gd'
    code=base[name].decode()
    marker='\tif not selector.is_empty():\n'
    old=marker
    code=patch(code,old,'''	# A repaired legacy front has no transition host to repaint its processing
	# word. Use the normal effect renderer on this surface only. Do not start
	# a transition, create a hidden source page or resume a script here.
	if ot_saved and not value.has("ot_approx_stage") and source_reference.get("source") == "OT" \\
			and source_reference.get("scene") == "s01_14j1.sob" and source_reference.get("step") == "line-154" \\
			and _ot_visual_scope.get("scene") == source_reference.scene and _ot_visual_scope.get("visit_id") == source_reference.get("visit_id") \\
			and _background_data.get("asset",{}).get("asset_key") == "OT:PIC.LPK/bg30a.elg" \\
			and _background_data.asset.get("image_selection_request",{}).get("site") == 6896 \\
			and _background_data.get("args",{}).get("ot_approx_bg_effects",{}).get("processing_word") == 1:
		if _ot_approx_host == null:
			_ot_approx_host = ApproxStageHost.new(self)
		_ot_approx_host.effects.paint(_background,_background_data,catalog)
'''+marker)
    delta[name]=code.encode()
    return delta
if __name__=='__main__':emit(r04(files()),'r04')
