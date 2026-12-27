extends RefCounted
## Called on a worker with one dedicated cache path per signed manifest entry.
## The owner serializes writes and must only consume the file after success.

const RELEASE := "https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/download/"
const MAX_BYTES := 360 * 1024 * 1024
const MAX_REDIRECTS := 4
const CONNECT_MS := 20000
const IDLE_MS := 30000
const PAUSED := "下载已暂停，继续时会检查已保存的数据。"
const STORAGE := "无法读写游戏数据，请检查设备剩余空间后重试。"
const NETWORK := "下载连接中断，请检查网络后重试。"
const TIMEOUT := "连接超时，请检查网络后重试。"
const INVALID := "服务器返回的数据范围或长度不符，请稍后重试。"
const CORRUPT := "游戏数据校验未通过，请重新下载此分段。"

static var _asset := RegEx.create_from_string(r"\A[A-Za-z0-9_-][A-Za-z0-9_.-]*/[A-Za-z0-9_-][A-Za-z0-9_.-]*\z")
static var _digest := RegEx.create_from_string(r"\A[0-9a-f]{64}\z")
static var _cdn := RegEx.create_from_string(r"\Ahttps://(release-assets|objects)\.githubusercontent\.com/[\x21-\x7e]+\z")


static func _release(url: String) -> bool:
	return url.length() <= 1024 and url.begins_with(RELEASE) and _asset.search(url.substr(RELEASE.length())) != null


static func _redirect(url: String) -> bool:
	# Preserve signed query bytes exactly. No credentials, arbitrary ports or HTTP.
	return _release(url) or (url.length() <= 8192 and not "#" in url and not "\\" in url and _cdn.search(url) != null)


static func _path(output: String) -> String:
	if not output.begins_with("/") or output.ends_with("/") or "\\" in output \
			or ":" in output or output.simplify_path() != output:
		return ""
	var root := OS.get_user_data_dir().trim_suffix("/") + "/"
	var folder := "/"
	if output.begins_with(root):
		# Avoid a JNI round-trip per disk operation on Android.
		folder = "user://"
	elif OS.has_feature("android"):
		return ""
	else:
		root = "/"
	var parts := output.substr(root.length()).split("/")
	for i in parts.size():
		var dir := DirAccess.open(folder)
		if not dir or parts[i].is_empty() or dir.is_link(parts[i]) \
				or (i == parts.size() - 1 and dir.dir_exists(parts[i])):
			return ""
		folder = folder.path_join(parts[i])
	return folder


static func _continued(progress: Callable, done: int, total: int) -> bool:
	if progress.is_valid():
		var result: Variant = progress.call(done, total)
		return not (result is bool and not result)
	return true


static func _verify(path: String, total: int, expected: String, progress: Callable) -> String:
	# Include the prefix saved by earlier runs. Keep exit responsive even on a slow disk.
	var file := FileAccess.open(path, FileAccess.READ)
	var hash := HashingContext.new()
	if not file or file.get_length() != total or hash.start(HashingContext.HASH_SHA256) != OK:
		return STORAGE
	var left := total
	while left > 0:
		var block := file.get_buffer(mini(1024 * 1024, left))
		if block.is_empty() or hash.update(block) != OK:
			return STORAGE
		left -= block.size()
		if not _continued(progress, total, total):
			return PAUSED
	return "" if hash.finish().hex_encode() == expected else CORRUPT


static func _wait(client: HTTPClient, done: int, total: int, progress: Callable) -> String:
	var deadline := Time.get_ticks_msec() + CONNECT_MS
	while client.get_status() in [HTTPClient.STATUS_RESOLVING, HTTPClient.STATUS_CONNECTING, HTTPClient.STATUS_REQUESTING]:
		if not _continued(progress, done, total):
			return PAUSED
		if Time.get_ticks_msec() >= deadline:
			return TIMEOUT
		if client.poll() != OK:
			break
		OS.delay_msec(10)
	match client.get_status():
		HTTPClient.STATUS_CONNECTED, HTTPClient.STATUS_BODY:
			return ""
		HTTPClient.STATUS_TLS_HANDSHAKE_ERROR:
			return "无法验证下载服务器的安全连接，请检查设备时间和网络后重试。"
		_:
			return NETWORK


static func _headers(client: HTTPClient) -> Dictionary:
	var headers := {}
	for line in client.get_response_headers():
		var split := line.find(":")
		if split <= 0:
			return {}
		var name := line.left(split).strip_edges().to_lower()
		if name in ["location", "content-length", "content-range", "content-encoding", "transfer-encoding"]:
			if headers.has(name):
				return {}
			headers[name] = line.substr(split + 1).strip_edges()
	return headers


static func _receive(client: HTTPClient, path: String, offset: int, total: int, progress: Callable) -> String:
	# A 200 response ignores Range. Overwrite from zero without truncating the
	# saved prefix if the user pauses before reaching the old high-water mark.
	var start := offset if client.get_response_code() == 206 else 0
	var file := FileAccess.open(path, FileAccess.READ_WRITE if offset > 0 else FileAccess.WRITE)
	if not file or file.get_length() != offset:
		return STORAGE
	file.seek(start)
	if file.get_position() != start:
		return STORAGE
	var pos := start
	var deadline := Time.get_ticks_msec() + IDLE_MS
	while pos < total:
		if not _continued(progress, maxi(offset, pos), total):
			return PAUSED
		if Time.get_ticks_msec() >= deadline:
			return TIMEOUT
		if client.get_status() != HTTPClient.STATUS_BODY or client.poll() != OK:
			return NETWORK
		var block := client.read_response_body_chunk()
		if block.is_empty():
			OS.delay_msec(10)
			continue
		if block.size() > total - pos:
			return INVALID
		if not file.store_buffer(block):
			return STORAGE
		pos += block.size()
		deadline = Time.get_ticks_msec() + IDLE_MS
	file.flush()
	if file.get_error() != OK or file.get_position() != total:
		return STORAGE
	return "" if _continued(progress, total, total) else PAUSED


static func _download(client: HTTPClient, url: String, path: String, offset: int, total: int, progress: Callable) -> String:
	var request := PackedStringArray(["User-Agent: Wingless-Android", "Accept-Encoding: identity"])
	if offset:
		request.append("Range: bytes=%d-" % offset)
	client.read_chunk_size = 128 * 1024
	for hop in MAX_REDIRECTS + 1:
		var slash := url.find("/", "https://".length())
		var host := url.left(slash).trim_prefix("https://")
		if client.connect_to_host(host, 443, TLSOptions.client()) != OK:
			return NETWORK
		var error := _wait(client, offset, total, progress)
		if not error.is_empty():
			return error
		if client.request(HTTPClient.METHOD_GET, url.substr(slash), request) != OK:
			return NETWORK
		error = _wait(client, offset, total, progress)
		if not error.is_empty():
			return error
		var status := client.get_response_code()
		var headers := _headers(client)
		if status in [301, 302, 303, 307, 308]:
			url = headers.get("location", "")
			if hop == MAX_REDIRECTS or not _redirect(url):
				return "下载地址跳转异常，请稍后重试。"
			client.close()
			continue
		if status not in [200, 206]:
			return "下载服务器暂时无法提供此文件（HTTP %d），请稍后重试。" % status
		# GitHub assets have fixed lengths. Never buffer unbounded HTTP chunks.
		var start := offset if status == 206 else 0
		if headers.has("transfer-encoding") or client.is_response_chunked() \
				or headers.get("content-encoding", "identity").to_lower() != "identity" \
				or headers.get("content-length") != str(total - start) \
				or client.get_response_body_length() != total - start:
			return INVALID
		if status == 206:
			if headers.get("content-range") != "bytes %d-%d/%d" % [start, total - 1, total]:
				return INVALID
		elif headers.has("content-range"):
			return INVALID
		return _receive(client, path, offset, total, progress)
	return NETWORK


static func fetch(part: Dictionary, output: String, progress: Callable) -> String:
	var size: Variant = part.get("bytes")
	if not part.get("url") is String or not _release(part.url) \
			or not part.get("sha256") is String or not _digest.search(part.sha256) \
			or not (size is int or size is float) or not (size > 0 and size <= MAX_BYTES) or int(size) != size:
		return "内置下载清单无效，请更新应用。"
	var path := _path(output)
	if path.is_empty():
		return "无法安全访问下载缓存。"
	var total := int(size)
	var offset := FileAccess.get_size(path) if FileAccess.file_exists(path) else 0
	if offset < 0:
		return STORAGE
	if offset > total:
		offset = 0
	if not _continued(progress, offset, total):
		return PAUSED
	if offset == total:
		var cached := _verify(path, total, part.sha256, progress)
		if cached != CORRUPT:
			return cached
		offset = 0
	var client := HTTPClient.new()
	var result := _download(client, part.url, path, offset, total, progress)
	client.close()
	if not result.is_empty():
		return result
	return _verify(path, total, part.sha256, progress)
