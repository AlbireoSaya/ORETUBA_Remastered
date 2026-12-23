extends RefCounted
## Optional Linux batch hashing. Every call reads the current named files;
## callers retain their normal FileAccess hash path when this is unavailable.
const PROGRAM := "/usr/bin/sha256sum"
const PROGRAM_SHA256 := "89f8c1d1ba3c76138f3771e1a91e2796ade6180b1c1e4258c04698ff32787c97"
const HEX := "0123456789abcdef"

static func files(paths: PackedStringArray) -> Dictionary:
	if OS.get_name() != "Linux" or paths.is_empty() or FileAccess.get_sha256(PROGRAM) != PROGRAM_SHA256:
		return {}
	var arguments := PackedStringArray(["--"])
	for path: String in paths:
		if not path.begins_with("/") or path.find("\n") >= 0 or path.find("\r") >= 0 or path.find("\\") >= 0 or path.to_utf8_buffer().has(0):
			return {}
		arguments.append(path)
	var output := []
	if OS.execute(PROGRAM, arguments, output, false) != 0 or output.size() != 1:
		return {}
	var records: PackedStringArray = output[0].split("\n", false)
	if records.size() != paths.size():
		return {}
	var hashes := {}
	for index: int in paths.size():
		var record: String = records[index]
		if record.length() != 66 + paths[index].length() or record.substr(64, 2) != "  " or record.substr(66) != paths[index]:
			return {}
		var digest := record.substr(0, 64)
		for digit: String in digest:
			if HEX.find(digit) < 0:
				return {}
		hashes[paths[index]] = digest
	return hashes
