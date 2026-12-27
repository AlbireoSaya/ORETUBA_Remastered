extends RefCounted
## Query the current context once at Android startup, before loading the game.
## Compatibility has no RenderingDevice. The default is for 4096-class GPUs.
const GL_MAX_TEXTURE_SIZE := 0x0D33
static var edge := 4096


static func start(diagnostic := false) -> void:
	RenderingServer.call_on_render_thread(_probe.bind(diagnostic))


static func _probe(diagnostic: bool) -> void:
	var rd := RenderingServer.get_rendering_device()
	var measured := rd.limit_get(RenderingDevice.LIMIT_MAX_TEXTURE_SIZE_2D) if rd != null else _gles_limit()
	if measured >= 2048:
		edge = measured
	if diagnostic:
		print("Wingless GPU texture limit measured=", measured, " effective=", edge,
				" render_thread=", RenderingServer.is_on_render_thread())


static func _gles_limit() -> int:
	if not OS.has_feature("android") or not Engine.has_singleton("JavaClassWrapper"):
		return 0
	var java: Variant = Engine.get_singleton("JavaClassWrapper")
	var gl: Variant = java.wrap("android.opengl.GLES20")
	var buffers: Variant = java.wrap("java.nio.ByteBuffer")
	var order: Variant = java.wrap("java.nio.ByteOrder")
	if gl == null or buffers == null or order == null:
		return 0
	# int[] arguments are copied by JavaClassWrapper. Use shared native-order
	# memory and ByteBuffer.getInt to avoid the Godot Object.get overload.
	var bytes: Variant = buffers.allocateDirect(4)
	if java.get_exception() != null or bytes == null:
		return 0
	bytes.order(order.nativeOrder())
	if java.get_exception() != null:
		return 0
	var ints: Variant = bytes.asIntBuffer()
	if java.get_exception() != null or ints == null:
		return 0
	gl.glGetIntegerv(GL_MAX_TEXTURE_SIZE, ints)
	if java.get_exception() != null:
		return 0
	var value: Variant = bytes.getInt(0)
	return value if java.get_exception() == null and value is int else 0
