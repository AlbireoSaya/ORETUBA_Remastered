extends RefCounted

const Receipt := preload("res://formal/profile_progress_receipt.gd")
const Rows := preload("res://formal/navigation_row_archive.gd")
const Domain := preload("res://formal/progress_domain.gd")
const FILE_NAME := "legacy-slot-layout.receipt"
# This HMAC domain attests only to how the legacy parser split one verified
# wire payload into row blocks. It conveys no Player or navigation admission.
const FORMAT := 0x57534c01
const MAX_BYTES := 8192


static func read_layout(candidate: Dictionary, root := "") -> PackedInt32Array:
	if root.is_empty():
		root = Domain.save_root()
	var body := Receipt.read_authenticated(root.path_join(FILE_NAME), FORMAT, MAX_BYTES)
	if body.is_empty():
		return PackedInt32Array()
	var record: Variant = bytes_to_var(body)
	if not record is Dictionary or record.get("source") != source_identity(candidate):
		return PackedInt32Array()
	var layout: Variant = record.get("rows")
	if not layout is PackedInt32Array or layout.size() > 2 * Rows.LEGACY_HINT_BLOCK_LIMIT:
		return PackedInt32Array()
	return layout


static func write_layout(candidate: Dictionary, layout: PackedInt32Array, root := "") -> void:
	if root.is_empty():
		root = Domain.save_root()
	if layout.is_empty() or layout.size() > 2 * Rows.LEGACY_HINT_BLOCK_LIMIT:
		return
	var body := var_to_bytes({"source": source_identity(candidate), "rows": layout})
	Receipt.write_authenticated(root.path_join(FILE_NAME), body, FORMAT, MAX_BYTES)


static func source_identity(candidate: Dictionary) -> Dictionary:
	var engine := Engine.get_version_info()
	return {"engine": [engine.hex, engine.hash], "block_rows": Rows.RECORDS_PER_BLOCK,
		"block_bytes": Rows.TARGET_BLOCK_BYTES, "path": candidate.path, "sequence": candidate.sequence, "format": candidate.format,
		"metadata_bytes": candidate.metadata_bytes, "decoded_bytes": candidate.decoded_bytes,
		"payload_bytes": candidate.payload_bytes, "hash": candidate.hash}
