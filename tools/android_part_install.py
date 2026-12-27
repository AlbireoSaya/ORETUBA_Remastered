"""Adapt the offline APK's installer in memory for the Android download build.

The downloader authenticates each whole part. The installer reads only the
signed ranges, keeping the original file checks, staging and commit protocol.
"""
import re

_STORAGE = '''static func _storage_path(path: String) -> String:
	# Validate the original spelling before switching backends. On Android
	# absolute paths use Java I/O, whose DirAccess cannot detect links.
	if not path.is_absolute_path() or path.simplify_path() != path:
		return ""
	var prefix := OS.get_user_data_dir().trim_suffix("/") + "/"
	if path.begins_with(prefix):
		path = "user://" + path.substr(prefix.length())
	if path.begins_with("user://"):
		# Content, staging and cached parts are all direct children.
		return path if path.get_base_dir() == "user://" and not path.get_file().is_empty() else ""
	return "" if OS.has_feature("android") else path


static func _open_part(path: String) -> FileAccess:
	path = _storage_path(path)
	if path.is_empty():
		return null
	if path.begins_with("user://"):
		var dir := DirAccess.open("user://")
		if not dir or dir.is_link(path.get_file()) or not dir.file_exists(path.get_file()):
			return null
	return FileAccess.open(path, FileAccess.READ)


'''

# JSON numbers in Godot are doubles. Check exact, nonnegative integers before
# converting to int, and check the entire layout before accepting any part.
_PARTS = r'''static func _byte_count(value: Variant) -> bool:
	return (value is float or value is int) and value >= 0 and value <= 9007199254740991 and value == int(value)


static func _digest(value: Variant) -> bool:
	return value is String and value.length() == 64 and value.is_valid_hex_number() \
			and value == value.to_lower() and value[0] not in ["+", "-"]


static func _part_name(part: Dictionary) -> String:
	return part.url.get_slice("?", 0).get_slice("#", 0).get_file()


static func _valid_parts(plan: Dictionary) -> bool:
	if not _digest(plan.get("content_sha256")) or not _digest(plan.get("layout_sha256")) \
			or (not CONTENT_SHA256.is_empty() and plan.content_sha256 != CONTENT_SHA256) \
			or not plan.get("parts") is Array or plan.parts.size() != plan.volumes.size():
		return false
	var files := {}
	for i in plan.parts.size():
		var part: Variant = plan.parts[i]
		var rows: Variant = plan.volumes[i]
		if not part is Dictionary or not part.get("url") is String or _part_name(part).is_empty() \
				or not _byte_count(part.get("bytes")) or not _digest(part.get("sha256")) \
				or not rows is Array or rows.is_empty():
			return false
		# The packer emits positive-length ranges in ascending part-relative order.
		var end := 0
		for row in rows:
			if not row is Array or row.size() != 4 or not row[0] is String or row[0].is_empty() \
					or files.has(row[0]) or not _byte_count(row[1]) or row[1] == 0 or not _digest(row[2]) \
					or not _byte_count(row[3]) or row[3] < end or row[1] > part.bytes - row[3]:
				return false
			end = int(row[3]) + int(row[1])
			files[row[0]] = row[1]
	for name in BETA_CHECKS:
		if not _byte_count(plan.checks.get(name)) or not files.has(name) or files[name] != plan.checks[name]:
			return false
	return true


'''

_INSTALLED = '''	# The packer can inline the signed content digest to skip parsing the
	# download layout on subsequent launches.
	var digest := CONTENT_SHA256
	if digest.is_empty():
		digest = _plan().get("content_sha256", "")
	return _marked(content_root, READY, digest) and existing_beta(content_root)
'''

_ORDER = '''	# Only named local parts can be sorted. install() itself accepts any
	# download path and always verifies against the next signed set of ranges.
	var names := PackedStringArray()
	for part: Dictionary in _plan().parts:
		names.append(_part_name(part))
	var slots := {}
	for path in paths:
		var index := names.find(path.get_file()) + 1
		if index == 0 or slots.has(index):
			return PackedStringArray()
		slots[index] = path
'''

_OPEN = '''	content_root = _storage_path(content_root)
	var source := _open_part(path)
	if not source or source.get_length() != int(plan.parts[info.completed].bytes):
		return _result(info.total, info.completed, "下载文件缺失或长度不符，请重试。")
'''

_SEEK = '''		# Ignore all container metadata, including ZIP paths, gaps and trailers.
		var offset := int(entry[3])
		source.seek(offset)
		if source.get_error() != OK or source.get_position() != offset:
			return "无法定位下载文件中的数据，请重试。"
		# Even a reusable staged file must match the incoming range.
'''


def patch(raw: bytes, content_sha256: str | None = None) -> bytes:
    """Return a light-client GDScript, rejecting unexpected installer layouts."""
    if content_sha256 is not None and (not isinstance(content_sha256, str)
                                       or not re.fullmatch('[a-f0-9]{64}', content_sha256)):
        raise ValueError('Invalid embedded Android content SHA-256')
    script = raw.decode('utf-8')

    def change(start, replacement, until=None, count=1):
        nonlocal script
        if script.count(start) != count or (until and script.count(until) != 1):
            raise ValueError('Unexpected Android data installer near ' + start.strip())
        if until:
            pos = script.index(start)
            start = script[pos:script.index(until, pos)]
        script = script.replace(start, replacement)

    change('never in a WLD', 'never in a download')
    change('const MAGIC := "WINGLESS-DATA/1\\n"', f'const CONTENT_SHA256 := "{content_sha256 or ""}"')
    change('static func _load_plan()', _STORAGE + _PARTS + 'static func _load_plan()')
    change('parsed.volumes.size() > 999:', 'parsed.volumes.size() > 999 \\\n\t\t\tor not _valid_parts(parsed):')
    change('\tvar hash := HashingContext.new()\n\thash.start(HashingContext.HASH_SHA256)\n'
           '\thash.update(raw)\n\tparsed["sha"] = hash.finish().hex_encode()\n', '')
    change('\t# App-managed content additionally needs the receipt for this build.\n'
           '\t# Hashing the bundled plan avoids constructing its thousands of rows.\n',
           '\tcontent_root = _storage_path(content_root)\n'
           '\tif content_root.get_file() != "content":\n\t\treturn false\n')
    change('\treturn _marked(content_root, READY, FileAccess.get_sha256(PLAN)) and existing_beta(content_root)\n',
           _INSTALLED)
    change('\tif content_root.is_empty():', '\tcontent_root = _storage_path(content_root)\n'
           '\tif content_root.is_empty():')
    change('\t\tvar file := FileAccess.open(content_root.path_join(name), FileAccess.READ)',
           '\t\tif not _prepare_path(content_root, name, false):\n\t\t\treturn false\n'
           '\t\tvar file := FileAccess.open(content_root.path_join(name), FileAccess.READ)')
    change('\t# On Android the absolute filesystem backend',
           '\tvar parent := _storage_path(content_root).get_base_dir()\n',
           '\treturn parent.path_join(".content-install-"')
    change('\tif not content_root.is_absolute_path()', '\tcontent_root = _storage_path(content_root)\n'
           '\tif content_root.get_file() != "content":\n', '\t\treturn _result(total, 0, "无效的内容目录。")')
    # rename_absolute always selects ACCESS_FILESYSTEM, even with two user:// paths.
    change('or DirAccess.rename_absolute(stage, content_root) != OK:',
           'or parent.is_link(stage.get_file()) or parent.rename(stage.get_file(), "content") != OK:')
    change('"Wingless-%03d.wld" % (completed + 1)', '_part_name(_plan().parts[completed])')
    change('static func _read_header(', '', 'static func ordered(')
    change('\t# SAF content URIs', '', '\tvar info := status(content_root)\n\tvar result := PackedStringArray()')
    change('\tvar prefix: PackedByteArray = (MAGIC', _ORDER, '\tfor i in range(info.completed + 1, info.total + 1):')
    change('WLD input counter', 'part input counter')
    change('暂存数据受损，请从 Wingless-%03d.wld 重新导入。', '暂存数据受损，请从第 %d 段重试。')
    change('已暂停校验。请重新选择最后一卷。', '已暂停校验。请继续安装。', count=2)
    change('\tif source.get_length() > 0 and source.get_length() != source.get_position() + total:', '',
           '\tvar directory := DirAccess.open(stage)')
    change('\t\t# Even when reusing a file, consume and authenticate the entire input.\n', _SEEK)
    change('\tif not source.get_buffer(1).is_empty():\n\t\treturn "分卷包含额外数据。"\n', '')
    change('\tvar header: PackedByteArray = (MAGIC', _OPEN,
           '\tvar stage := _stage(content_root, plan)\n\tif not DirAccess.dir_exists_absolute(stage)')

    # Completed installs depend only on content. All remaining identifiers are
    # for staging, including interrupted first writes and verification rollback.
    change('READY, plan.sha)', 'READY, plan.content_sha256)', count=2)
    change('plan.sha', 'plan.layout_sha256', count=9)
    change('已有其他内容或内容损坏。为保护原文件，导入已停止。',
           '已有数据与当前版本不符，原文件已保留。可用完整离线版覆盖安装，保留游戏进度。')
    change('\tvar expected := {READY: 64}', '\tif not _marked(stage, READY, plan.content_sha256):\n'
           '\t\treturn false\n\tvar expected := {READY: 64}')
    change('\t\texpected[".volume-%03d" % i] = 64', '\t\tvar marker := ".volume-%03d" % i\n'
           '\t\tif not _marked(stage, marker, plan.layout_sha256):\n\t\t\treturn false\n\t\texpected[marker] = 64')
    return script.encode('utf-8')
