extends RefCounted

# Original SNOW_0 through SNOW_4 and the seeded original 80 ms node samples.
const BYTES := 270180
const FRAME_COUNT := 1501
static var TEXTURES: Array = JSON.parse_string(FileAccess.get_file_as_string("res://private_native/snow.json"))
static var FRAMES:String = preload("res://fast/literals.gd").read(70351,97348,133132,"2acbc3cd447fcd37e56aa894e6cca3c6ab657bd21c0a178884b17a640f1e71ad",false)

const RESTORE_BYTES := 81180
static var RESTORE_FRAMES:String = preload("res://fast/literals.gd").read(167699,46405,62084,"e3fa82770899564162231523d8a4b9e4f80e686ab5832331375249d6315f221f",false)
