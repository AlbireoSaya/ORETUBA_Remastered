# Numerical samples, 65 columns and four rows per eye. Each piece is
# addressed by its card, including story-only changes of source geometry.
func _bind_folds(card: Dictionary, count: int) -> bool:
	_mat.set_shader_parameter(&"lf_valid",false)
	_mat.set_shader_parameter(&"lf_guide",null)
	if count == 0 or card.get("fixed_expression",false) or not card.has("lf_guide"):
		return true
	var ref: Dictionary = card.lf_guide
	var size := 65*4*count*16
	if count > MAX_EYES or ref.bytes != size or ref.offset < 0:
		return false
	var stream := FileAccess.open("res://motion/events/folds.bin",FileAccess.READ)
	if stream == null or int(ref.offset)+size > stream.get_length():
		return false
	stream.seek(int(ref.offset))
	var samples := stream.get_buffer(size)
	stream.close()
	var check := HashingContext.new()
	if samples.size() != size or check.start(HashingContext.HASH_SHA256) != OK or check.update(samples) != OK:
		return false
	if check.finish().hex_encode() != ref.digest:
		return false
	var field := Image.create_from_data(65,4*count,false,Image.FORMAT_RGBAF,samples)
	if field == null or field.is_empty():
		return false
	var table := ImageTexture.create_from_image(field)
	if table == null:
		return false
	_mat.set_shader_parameter(&"lf_guide",table)
	_mat.set_shader_parameter(&"lf_valid",true)
	return true

