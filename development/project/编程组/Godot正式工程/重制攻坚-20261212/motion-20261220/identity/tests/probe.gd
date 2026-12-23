extends RefCounted
## Optional launcher probe. Never included in production.txt. No actor, rendering, stage or user data.
const Identity := preload("res://motion/identity.gd")


static func check() -> Dictionary:
	return _run(false)


static func check_all() -> Dictionary:
	return _run(true)


static func _assert(report: Dictionary, value: bool, label: String) -> void:
	if value:
		return
	report.ok = false
	if report.errors.size() < 16:
		report.errors.append(label)


static func _run(full: bool) -> Dictionary:
	var started := Time.get_ticks_usec()
	var summary := {"whole":0,"secondary":0,"legacy":0,"products":0,"negative":0,"variants":{}}
	var result := {"ok":true,"errors":[],"summary":summary}
	var chosen := {}
	for source: String in ["OT","OTA","OTR","OTV","NP","Prelude"]:
		var path := "res://motion/identity/source-" + source + ".json"
		if not FileAccess.file_exists(path):
			_assert(result,false,"missing " + source)
			continue
		var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
		if not data is Dictionary or not data.get("views") is Array:
			_assert(result,false,"bad source " + source)
			continue
		var assets: Array = data.views
		for scene: String in data.scenes:
			for compact: Array in data.scenes[scene]:
				var row: Array = assets[int(compact[3])]
				var tag := "%s/%s/%s" % [source,compact[2],row[6]]
				if chosen.has(tag) and not full:
					continue
				var q := {"source":source,"scene":scene,"asset_key":row[1],"site":compact[0],
					"role":compact[2],"use_id":compact[1]}
				var context := {"source":source,"scene":scene,"step":"probe"}
				var dims := Vector2i(int(row[2][0]),int(row[2][1]))
				var found := Identity.resolve(q,dims,context)
				_assert(result,found.get("id") == row[0] and found.get("face_only") == row[11],tag + " " + str(q.use_id))
				if row[11]:
					summary.secondary += 1
					_assert(result,found.get("eligible") == false,"secondary admitted")
				else:
					summary.whole += 1
					var profile := Identity.profile(row[0])
					_assert(result,found.get("transform") == row[3] and found.get("image_size") == profile.get("size")
						and found.get("body") is Dictionary and found.get("facial") is Dictionary and not str(found.get("character_id","")).is_empty(),tag + " profile")
				if chosen.has(tag):
					continue
				chosen[tag] = true
				var asset := {"image_selection_request":q}
				if source == "Prelude":
					asset = {"source_bookmark_picture":{"request":q}}
				elif row[6] == "pc_r16":
					asset["scoped_pc_portrait"] = {"recipe":row[12],"original_sha256":row[13],
						"native_size":row[4],"native_origin":row[5],"request":q}
				_assert(result,Identity.resolve(asset,dims,context).get("id") == row[0],tag + " wrapped")
				for field: String in ["scene","role","site","asset_key","source","use_id"]:
					var bad := q.duplicate(true)
					bad[field] = -1 if field == "use_id" else ".invalid"
					_assert(result,Identity.resolve(bad,dims,context).is_empty(),tag + " " + field)
					summary.negative += 1
				_assert(result,Identity.resolve(asset,dims + Vector2i(1,0),context).is_empty(),tag + " dimensions")
				summary.negative += 1
		var one := false
		for scene: String in data.media:
			for id: String in data.media[scene]:
				if one and not full:
					break
				var art := Identity.by_id(id)
				var size: Array = art.get("size",[0,0])
				var dims := Vector2i(int(size[0]),int(size[1]))
				var digest := str(art.get("sha256",""))
				var uri := "res://media/" + digest.left(2) + "/" + digest + ".png"
				var asset := {"operation":"file","files":{"main":uri},"geometry":{"raster_size":size},"runtime_binding":null}
				var context := {"source":source,"scene":scene,"step":"probe"}
				_assert(result,Identity.resolve(asset,dims,context).get("id") == id,"legacy " + id)
				if not one:
					_assert(result,Identity.resolve(asset,dims).is_empty(),"legacy without context")
					asset.files.main = "res://wrong/" + digest + ".png"
					_assert(result,Identity.resolve(asset,dims,context).is_empty(),"legacy URI")
					summary.negative += 2
				one = true
				summary.legacy += 1
			if one and not full:
				break
		for key: String in data.products:
			var record: Array = data.products[key]
			var proof: Dictionary = record[1]
			var asset := {"exact_product_actor_recipe":proof,"files":record[2],"geometry":record[3],"operation":"replace_rgba","runtime_binding":null}
			var context := {"source":source,"scene":proof.scene,"step":proof.step}
			var response := Identity.resolve(asset,Vector2i(810,998),context)
			_assert(result,response.get("id") == record[0],"product " + str(record[0]))
			summary.products += 1
			var invalid := asset.duplicate(true)
			invalid.geometry.patch_rect[0] += 1
			_assert(result,Identity.resolve(invalid,Vector2i(810,998),context).is_empty(),"product patch")
			summary.negative += 1
			if not full:
				break
	if full:
		_assert(result,summary.whole == 24456 and summary.secondary == 259 and summary.products == 60,"coverage")
	_assert(result,chosen.size() >= 12,"source/role coverage")
	summary.variants = chosen.keys()
	summary.usec = Time.get_ticks_usec() - started
	return result
