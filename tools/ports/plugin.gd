@tool
extends EditorPlugin

# The beta uses reads of its own GDScript sources and imported resource maps.
# Running them through the editor import pipeline again changes those bytes.
class Payload extends EditorExportPlugin:
	func _get_name() -> String:
		return "WinglessPayload"

	func _export_begin(_features: PackedStringArray, _debug: bool, _path: String, _flags: int) -> void:
		var plan: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://.stage/export.json"))
		for key: String in plan.files:
			add_file("res://" + key, FileAccess.get_file_as_bytes("res://.stage/data/" + key), false)
		for library: Array in plan.libs:
			add_shared_object("res://.stage/lib/" + library[0], PackedStringArray(library[1]), library[2])
		for entry: String in plan.static:
			# Mirror Godot's static GDExtension registration in the iOS host.
			add_apple_embedded_platform_cpp_code("""
extern void register_dynamic_symbol(char *, void *);
extern void add_apple_embedded_platform_init_callback(void (*)());
extern "C" void @ENTRY@();
static void register_@ENTRY@() {
	register_dynamic_symbol((char *)"@ENTRY@", (void *)&@ENTRY@);
}
namespace {
	struct Load_@ENTRY@ {
		Load_@ENTRY@() { add_apple_embedded_platform_init_callback(register_@ENTRY@); }
	} guard_@ENTRY@;
}
""".replace("@ENTRY@", entry))
			add_apple_embedded_platform_linker_flags("-Wl,-u,_" + entry)
		if "wingless_apple_video_init" in plan.static:
			add_apple_embedded_platform_linker_flags("-framework AVFoundation -framework Foundation -framework CoreMedia -framework CoreVideo -framework CoreFoundation -lobjc")
		print("Wingless export ", plan.files.size(), " payload files and ", plan.libs.size(), " native libraries.")

var _exporter: Payload

func _enter_tree() -> void:
	_exporter = Payload.new()
	add_export_plugin(_exporter)

func _exit_tree() -> void:
	remove_export_plugin(_exporter)
	_exporter = null
