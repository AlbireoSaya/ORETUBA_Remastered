"""Use the 1440-pixel OT playfield only for verified 1.8x legacy portraits."""
from r04 import *
from audit import scan,Counter,defaultdict
def inventory():
    rows,moves=scan()
    native=defaultdict(set)
    reports={}
    for leaf in ['source-visual-program','whole-owner-program','opening-owner-program','inherited-owner-program']:
        p=DATA/('presentation-ot-'+leaf+'-v1.json')
        scenes=j(p)['scenes']
        visits=Counter()
        for sc in scenes:
            for act in sc['actions']:
                for op in act['operations']:
                    if op['method']=='portrait_effect' and op['args'].get('effect_word')==1:
                        visits[sc['scene']]+=1
                    if op['method']=='actor':
                        for key,asset in op.get('bindings',{}).items():
                            geo=asset.get('geometry',{})
                            if geo.get('native_origin') and geo.get('native_size'):native[key.lower()].add(tuple(geo['native_origin']+geo['native_size']))
        reports[leaf]={'sha':sha(p.read_bytes()),'scenes':len(scenes),'effect_1':visits}
    for row in rows:
        for native_source in row['native']:native[row['key']].add(tuple(native_source[1:]))
    frames={}
    def classify(row):
        if row['bound']=='unresolved':return 'unresolved'
        if row['kind']!='bottom':return row['kind']
        sizes=native[row['key']]
        if len(sizes)!=1:return 'absent_or_ambiguous'
        x,y,w,h=next(iter(sizes))
        if y+h!=600:return 'native_nonbottom'
        if row['raster']!=[2*w,2*h]:return 'non_2x'
        if max(abs(a-b*1.8)for a,b in zip(row['rect'][2:],(w,h)))>.51:return 'authored_scale'
        assert len(row['sha'])==64 and frames.setdefault(row['sha'],[w,h])==[w,h]
        return 'matched'
    for row in rows:
        row['reason']=classify(row)
        row['source_grid']=sorted(native[row['key']])
    for row in rows:
        g=frames.get(row['sha'])
        trigger=bool(g and row['raster']==[x*2 for x in g] and sum(row['rect'][1::2])==1080
            and max(abs(a-b*1.8) for a,b in zip(row['rect'][2:],g))<=.51)
        assert trigger==(row['reason']=='matched'),row
    return frames,rows,moves,reports
def r05(base,frames):
    delta=r04(base)
    name='formal/presentation_stage.gd'
    code=delta[name].decode()
    old='\t\t\tif not _show_sprite(command, args, asset, catalog):'
    code=patch(code,old,'''			if source == "OT" and command == "stage.sprite_show" and args.get("operation") in ["chr_add","chr_expr"]:
				args = _ot_portrait_frame(args,asset)
'''+old)
    old='\t\t\trect.position = _sprite_nodes[key].position * canvas / size.max(Vector2.ONE)'
    code=patch(code,old,old+'''
			if canvas == Vector2(1440,1080) and args.get("clip_to_canvas",false) and _ot_projected_portrait(current):
				var scale_factor := minf(size.x/canvas.x,size.y/canvas.y)
				if scale_factor > 0.0:
					rect.position = (_sprite_nodes[key].position-(size-canvas*scale_factor)*0.5)/scale_factor''')
    old='\tvar target := _vector(args.get("position"), Vector2.ZERO) * canvas / _canvas(args)'
    code=patch(code,old,old+'''
	if _canvas(args) == Vector2(1920,1080) and _ot_projected_portrait(data):
		target = _vector(args.get("position"),Vector2.ZERO) - Vector2(240,0)''')
    old='\t\tif _show_sprite("stage.sprite_show", args, asset, catalog):'
    code=patch(code,old,'''		if not ot_saved and portrait_source == "OT" and not layer.has("motion") and not layer.has("source_position"):
			args = _ot_portrait_frame(args,asset)
'''+old)
    logic=(HERE/'frame.gd.inc').read_text(encoding='utf8')
    code+='\n'+patch(logic,'@PINS@',json.dumps(frames,separators=(',',':'),sort_keys=True,indent=None).replace('],','],\n'))+'\n'
    delta[name]=code.encode()
    return delta
if __name__=='__main__':
    frames,rows,moves,reports=inventory()
    print('frames',len(frames),'all',Counter(r['reason'] for r in rows),'uncovered',Counter(r['reason'] for r in rows if r['cover']=='none'))
    emit(r05(files(),frames),'r05')
