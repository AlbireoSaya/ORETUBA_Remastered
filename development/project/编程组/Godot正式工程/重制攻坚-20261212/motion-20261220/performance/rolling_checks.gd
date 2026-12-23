# QA fixtures are already decoded by the isolated owner as file-backed tests.
# This function creates no images. Each task works on a fresh Job instance.
func _rolling_limits(base_path: String, current: String, large: Dictionary, small: Dictionary) -> void:
	var main: String = large.sha256
	var patch: String = small.sha256
	checks.dual_cpu = Pictures._preflight_worker_limit(1,-1)==0 and Pictures._preflight_worker_limit(2,-1)==0
	checks.small_pool = Pictures._preflight_worker_limit(8,0)==0 and Pictures._preflight_worker_limit(8,1)==0
	checks.worker_budget = Pictures._preflight_worker_limit(3,-1)==1 and Pictures._preflight_worker_limit(12,-1)==2 and Pictures._preflight_worker_limit(40,2)==2
	var a := Pictures.OpeningBackgrounds.Job.new(base_path,large)
	var b := Pictures.OpeningBackgrounds.Job.new(current,small)
	var single := Pictures.RasterWindow.new()
	single.workers = 1
	single.queue = [a,b]
	var first := single.prepare(main)
	checks.one_in_flight = first and single.ids.size()==1 and single.raster_bytes==1024 and single.file_bytes==99
	var accepted := single.claim(main)
	checks.joined_once = accepted==a and a.image!=null and single.ids==[-1]
	single.advance(true)
	checks.next_issued = single.ids.size()==1 and single.at==1 and single.queue[0]==null and single.raster_bytes==256 and single.file_bytes==92
	checks.unexpected_sha = not single.prepare(main) and single.ids.is_empty() and b.image!=null
	checks.closed = single.workers==0 and single.queue.is_empty() and single.raster_bytes==0 and single.file_bytes==0
	var capped := Pictures.RasterWindow.new()
	var over := Pictures.OpeningBackgrounds.Job.new(base_path,large)
	over.raster = Vector2i(4096,4096)
	capped.workers = 2
	capped.queue = [over]
	checks.raster_cap = not capped.prepare(main) and capped.ids.is_empty() and capped.raster_bytes==0 and over.image==null
	var bigger := Pictures.OpeningBackgrounds.Job.new(base_path,large)
	bigger.bytes = 24*1024*1024+1
	capped.workers = 2
	capped.queue = [bigger]
	checks.file_cap = not capped.prepare(main) and capped.ids.is_empty() and capped.file_bytes==0 and bigger.image==null
	var boundary := Pictures.RasterWindow.new()
	boundary.workers = 2
	boundary.queue = [Pictures.OpeningBackgrounds.Job.new(current,small),over]
	var stage := boundary.prepare(patch)
	checks.boundary = stage and boundary.ids.size()==1 and boundary.raster_bytes==256
	if stage:
		boundary.claim(patch)
		boundary.advance(true)
	checks.after_boundary = not boundary.prepare(main) and boundary.ids.is_empty() and boundary.workers==0
	var stopped := Pictures.RasterWindow.new()
	stopped.workers = 2
	var left := Pictures.OpeningBackgrounds.Job.new(base_path,large)
	var right := Pictures.OpeningBackgrounds.Job.new(current,small)
	stopped.queue = [left,right]
	var started := stopped.prepare(main)
	stopped.advance(false)
	checks.abort_drain = started and stopped.ids.is_empty() and stopped.queue.is_empty() and left.image!=null and right.image!=null
	var outer := Pictures.RasterWindow.new()
	var nested := Pictures.RasterWindow.new()
	outer.queue = [Pictures.OpeningBackgrounds.Job.new(base_path,large)]
	nested.queue = [Pictures.OpeningBackgrounds.Job.new(current,small)]
	outer.workers = 1
	nested.workers = 1
	var both := outer.prepare(main) and nested.prepare(patch)
	nested.close()
	checks.nested = both and nested.ids.is_empty() and outer.ids.size()==1 and outer.claim(main)!=null
	outer.advance(true)
	checks.nested_done = outer.ids.is_empty() and outer.queue.is_empty() and outer.workers==0
	var orphan := Pictures.RasterWindow.new()
	orphan.workers = 1
	var abandoned := Pictures.OpeningBackgrounds.Job.new(base_path,large)
	orphan.queue = [abandoned]
	var owner: WeakRef = weakref(orphan)
	var active := orphan.prepare(main)
	orphan = null
	checks.early_release = active and owner.get_ref()==null and abandoned.image!=null
	var released := Pictures.RasterWindow.new()
	released.workers = 2
	released.queue = [Pictures.OpeningBackgrounds.Job.new(base_path,large),Pictures.OpeningBackgrounds.Job.new(current,small)]
	var private_job: WeakRef = weakref(released.queue[1])
	var launched := released.prepare(main)
	released.close()
	released.close()
	checks.repeat_close = launched and private_job.get_ref()==null and released.ids.is_empty() and released.queue.is_empty()
