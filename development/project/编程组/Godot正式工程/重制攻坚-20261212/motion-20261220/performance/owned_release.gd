# A real worker blocks behind a semaphore. The caller gives up its final
# reference while that task is observably unfinished. Production never uses
# this delay. All tests use the historical synthetic fixtures.
class ReleaseJob extends Pictures.OpeningBackgrounds.Job:
	var entered := Semaphore.new()
	var proceed := Semaphore.new()

	func _init(input_path: String, pin: Dictionary) -> void:
		super(input_path,pin)

	func decode() -> void:
		entered.post()
		proceed.wait()
		super.decode()


class ReleaseClient extends RefCounted:
	var window: Pictures.RasterWindow


var release_detail := {}


func _midway(owner: Pictures.RasterOwner, base_path: String, large: Dictionary, explicit: bool) -> Dictionary:
	var job := ReleaseJob.new(base_path,large)
	var client := ReleaseClient.new()
	client.window = owner.issue()
	client.window.workers = 1
	client.window.queue = [job]
	var borrower: WeakRef = weakref(client)
	var window: WeakRef = weakref(client.window)
	var ids: Array = client.window.ids
	var queued: Array = client.window.queue
	var active := client.window.prepare(large.sha256)
	var started := false
	var deadline := Time.get_ticks_msec()+1500
	while active and Time.get_ticks_msec()<deadline:
		if job.entered.try_wait():
			started = true
			break
		OS.delay_msec(1)
	client = null
	var midway: bool = active and started and borrower.get_ref()==null and window.get_ref()!=null and ids.size()==1 \
		and job.image==null and not WorkerThreadPool.is_task_completed(ids[0])
	job.proceed.post()
	# Record the cancellation result before invoke() can do fallback cleanup.
	var details := {"requested":active,"worker_entered":started,"borrower_gone_mid_task":midway}
	if explicit:
		owner.cancel()
		details["ids_gone_in_callback"] = ids.is_empty()
		details["queue_gone_in_callback"] = queued.is_empty()
		details["result_in_callback"] = job.image!=null
		details["window_gone_in_callback"] = window.get_ref()==null
		details["permission_gone_in_callback"] = owner.issue()==null
	release_detail["cancel" if explicit else "return"] = details
	return {"ids":ids,"queued":queued,"token":window,"job":job,"client":borrower,"midway":midway}


func _protected_release(base_path: String, large: Dictionary) -> void:
	var bare := Pictures.RasterWindow.new()
	bare.workers = 2
	var unclaimed := Pictures.OpeningBackgrounds.Job.new(base_path,large)
	bare.queue = [unclaimed]
	checks.unleased_denied = not bare.prepare(large.sha256) and bare.ids.is_empty() and bare.queue.is_empty() and unclaimed.image==null
	var owner := Pictures.RasterOwner.new()
	checks.owner_idle = owner.issue()==null
	var result: Dictionary = owner.invoke(_midway.bind(base_path,large,true))
	var details: Dictionary = release_detail.cancel
	checks.mid_task_release = result.midway and details.borrower_gone_mid_task
	checks.cancel_inside = details.ids_gone_in_callback and details.queue_gone_in_callback and details.result_in_callback and details.window_gone_in_callback and details.permission_gone_in_callback
	checks.early_release = result.midway and result.client.get_ref()==null and result.token.get_ref()==null and result.job.image!=null
	checks.queue_cleared = result.ids.is_empty() and result.queued.is_empty()
	var fallback: Dictionary = owner.invoke(_midway.bind(base_path,large,false))
	checks.early_return = fallback.midway and fallback.client.get_ref()==null and fallback.token.get_ref()==null and fallback.job.image!=null
	checks.early_return_drain = fallback.ids.is_empty() and fallback.queued.is_empty() and owner.issue()==null
