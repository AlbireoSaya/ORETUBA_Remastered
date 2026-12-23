from pathlib import Path
import re
Q=Path(__file__).resolve().parent
s=(Q/'ot.gdpart').read_text('utf-8')
# Wait until each native transition has had its actual duration; do not stop
# on a white frame that still belongs to the incoming page.
s=s.replace('"solid":under','"flash":pr._np_r10._flash.color.to_html() if _scene().begins_with("NP:") else "","front":pr._ota_original_stage._front if _scene().begins_with("OTA:") and pr._ota_original_stage!=null else -1,"solid":under')
s=s.replace('await wait_s(.23)','await wait_s(1.2)')
s=s.replace('var expiry:=Time.get_ticks_msec()+22000','var expiry:=Time.get_ticks_msec()+36000')
s=s.replace('var max_lines:int={1:13,2:50,13:10}.get(n,6)','var max_lines:int=LIMITS[n]')
s=s.replace(' or (_mask_steps.size()>=4 and _mask_distinct.size()>=2 and n!=13)','')
s=s.replace('if _mask_enabled and ("fallback"','if _mask_enabled and ("fallback"')
s=s.replace('data.recall.cases[tag]=row','data.recall.cases[tag]=row\n\t\trow.before=JSON.stringify(profile_before).sha256_text()')
s=s.replace('row.profile_restored=game._session.profile()==profile_before','row.profile_restored=game._session.profile()==profile_before\n\t\trow.after=JSON.stringify(game._session.profile()).sha256_text()')
s=s.replace('if not check(returned and album._tab==','if not check(returned and row.profile_restored and album._tab==')
s=s.replace('var _mask_steps:=[]','var _mask_steps:=[]\nvar _verify_calls:=[]')
s=s.replace('if not _mask_enabled or not game._gallery_recall.active() or state.get("kind")!="line":return','''if not _mask_enabled or not game._gallery_recall.active():return
	var cmd:Dictionary=state.get("action",{})
	if cmd.has("ot_recall_visit"):
		var claim:Dictionary=cmd.ot_recall_visit
		_verify_calls.append([_step(),claim.get("G892",-1),claim.has("prefix"),cmd.has("source_scope_receipt")])
	if state.get("kind")!="line":return''')
s=s.replace('_mask_steps=[]\n','_mask_steps=[]\n\t\t_verify_calls=[]\n')
s=s.replace('var row:={"from_error"', 'var row:={"claims":_verify_calls,"from_error"')
s=s.replace('row.open=_mask_snapshot()', 'row.open=_mask_snapshot()\n\t\trow.turn=Time.get_ticks_msec()')
s=s.replace('row.last=_mask_snapshot()','row.last=_mask_snapshot()\n\t\trow.elapsed_ms=Time.get_ticks_msec()-row.turn')
for name,limit in [('longot',{3:25,5:56,6:20,7:73,8:45,11:17,12:36,13:11}),('longside',{14:23,15:12,16:4,17:9,18:20,19:9,20:21,21:37,22:5,23:16,24:14,25:34,26:20})]:
 gd=re.sub(r'for n:int in \[.+?\]:', 'for n:int in '+str(list(limit))+':',s).replace('LIMITS',str(limit))
 (Q/(name+'.gdpart')).write_text(gd,encoding='utf-8',newline='\n')
