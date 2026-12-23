"""Timed story-texture diagnostic in a checked all-ages gallery view. Does not advance a route."""
from pathlib import Path
import sys
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from win_e import checked,need
def clock_body(body,spec):
    need(set(spec['story'])<=set(['25996','63795']),'limited gallery-hosted story textures')
    natural=checked(Q.parents[1]/'eyelids-20261222/qa/natural_new.gdpart','b7cf5647ce9f2399cc50b79aeb9e70226b92123641a872c8b64c135984270e39').read_text('utf8')
    header=body[:body.index('func verify_frame(')]
    prep=body[body.index('func examine('):body.index('\tvar record:={"entry":entry')]
    prep=prep.replace('var pic=viewer._picture','var pic:TextureRect=viewer._picture')
    watch=r'''
	var verify:=func(_check_access:bool)->bool:
		return guarded_view() and gate(selected()) and selected().id==id and viewer._picture==pic and panel.texture==art and panel.visible
	if not verify.call(true):return false
	service._watch(panel,art,entry,{},{},verify)
	await settle(3)
	if not service._live.has(panel.get_instance_id()) or service._live.size()!=2:return false
	var record:Dictionary=service._live[panel.get_instance_id()]
	var layer=panel.get_node_or_null("MotionEvent")
	if not is_instance_valid(layer) or not layer._mesh.is_visible_in_tree() or layer._mesh.texture!=art:return false
	if record.layer.get_ref()!=layer or not is_same(entry,record.entry) or record.time<=0.:return false
	var details:={"id":id,"uid":uid,"name":entry.id,"mode":entry.mode,"source":entry.sha,"group":dest,"blinks":[]}
	details.scope="story texture and card with real service clock in gallery viewport; no script progression"
'''
    rest=natural[natural.index('\tdetails.shader='):]
    rest=rest.replace('TAGS[id]','TAGS[uid]').replace('EYES[id]','EYES[uid]').replace('details.source!=row.image.sha256','details.source!=entry.sha')
    rest=rest.replace('var source:Vector2=pic.texture.get_size()','var source:Vector2=art.get_size()').replace('row.image.size[','entry.size[')
    rest=rest.replace('var target:=source*minf(1440./source.x,1080./source.y)','var source_view:=pic.texture.get_size()\n\tvar target:=source_view*minf(1440./source_view.x,1080./source_view.y)')
    rest=rest.replace('service._live.get(pic.get_instance_id())','service._live.get(panel.get_instance_id())')
    rest=rest[:rest.rindex('\treturn true')] + r'''	service._drop(panel.get_instance_id())
	panel.queue_free()
	await settle(2)
	return service._live.size()==1 and guarded_view() and gate(selected()) and selected().id==id
'''
    script=header+natural[:natural.index('func examine(')]+prep+watch+rest+'\n'+body[body.index('func run_case('):]
    need(not any(s in script for s in ['apply_frame(','set_process(','set_shader','time_scale=','time_scale =','record.time=','record.state.t=']),'timing override')
    return script
if __name__=='__main__':
    code=checked(Q/'observe.py','a204ee48aa436527033da2778d37f4e88347bfe5c7612ee5b221d04d2e1a2e8c').read_text('utf8')
    code=code.replace("choices=['natural','story','gallery','quality']","choices=['story']")
    code=code.replace("natural=a.kind=='natural'","natural=a.kind=='story'").replace("'kind':a.kind","'kind':'natural-story'")
    token="        body=body.replace('__SIZE__'"
    need(code.count(token)==1,'mount code')
    code=code.replace(token,'        body=clock_body(body,spec)\n'+token)
    exec(compile(code,str(Q/'observe.py'),'exec'),globals())
