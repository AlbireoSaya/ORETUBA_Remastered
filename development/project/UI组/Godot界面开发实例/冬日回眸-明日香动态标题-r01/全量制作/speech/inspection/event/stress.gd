extends RefCounted
## Natural-time samples around the largest predicted *local* strains.
## Run only on the signed clean stage, independently of eyelid trials.
const PAIRS := {85:["cg:cg_nar04",6.2],165:["cg:mis76",6.2],211:["cg:xx_67",6.4],214:["cg:yy_02",6.6]}
const CARDS := "93bf0f395611d28b027cae70c137246749937793d2429cb87b2b20d604042d3d"
const ORDER := "ec55609d2ae803207245d485d4b501d267513400b01373fef1e2a8ff7a5346ab"
const SHADER := "3b0bfa7ea32fc01e22ad263ac67859c8752d43a08fdc938e3eb4aa46762202e7"

func run(host:SceneTree) -> Dictionary:
	var failures:Array=[]
	if FileAccess.get_sha256("res://motion/cg/index.json")!=CARDS or FileAccess.get_sha256("res://motion/cg/paper.gdshader")!=SHADER:
		return {"ok":false,"failures":["Expected baseline CG stage"]}
	var gallery:Array=host.data("catalog/index.json").cg
	var cards:Dictionary=host.data("cg/index.json").items
	var order:=""
	for r:Dictionary in gallery:
		order+=str(r.id)+" "+str(r.sha256)+"\n"
	if order.sha256_text()!=ORDER or host.root.size!=Vector2i(1440,1080) or host.current_scene!=null:
		return {"ok":false,"failures":["Expected signed list and clean viewport"]}
	var stage:Control=load("res://motion/cg/stage.gd").new()
	host.root.add_child(stage)
	await host._frames(3)
	var empty:String=host.stamp()
	var report:Dictionary={}
	for key:int in PAIRS:
		var q:Dictionary=gallery[key-1]
		var ref:String=PAIRS[key][0]
		var peak:float=PAIRS[key][1]
		if q.id!=ref or not q.eligible or q.mode!="motion" or q.sha256!=cards[ref].sha256 or q.file!="res://motion/assets/"+q.sha256+".blob":
			failures.append("Ownership "+ref)
			break
		stage.select(q,true)
		report[ref]={"n":key,"sha256":q.sha256,"phases":{}}
		var stops:Dictionary={"art":.9,"early":.6,"before":peak-.2,"peak":peak,"after":peak+.2,"later":peak+1.75,"return":peak}
		for tag:String in stops:
			stage.tick(0.,{"t":stops[tag],"original":tag=="art"})
			await host._frames(2)
			var sample:Dictionary=stage.snapshot()
			if not sample.ready or sample.id!=ref or sample.mode!="dynamic" or sample.loading or sample.original!=(tag=="art"):
				failures.append("Frame "+ref+" "+tag)
				break
			var rec:Dictionary={"n":key,"id":ref,"t":stops[tag],"rgb":host.stamp(),"channels":sample.channels}
			if tag not in ["art","return"]:
				host.shot("stress-%03d-"%key+tag,rec)
			if tag=="return" and rec.rgb!=report[ref].phases.peak.rgb:
				failures.append("Non-repeatable peak "+ref)
			report[ref].phases[tag]=rec
		stage.clear()
		await host._frames(2)
		if host.stamp()!=empty or stage.snapshot().ready:
			failures.append("Exit "+ref)
	stage.queue_free()
	await host._frames(2)
	return {"ok":failures.is_empty() and report.size()==4,"failures":failures,"measurements":report,
		"order":ORDER,"cards":CARDS,"shader":SHADER,"blank":empty}

