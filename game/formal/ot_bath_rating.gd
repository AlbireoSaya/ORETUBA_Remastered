extends RefCounted
## beta1 r05 omitted the OT bath sequence. Keep the mirror playable and
## distinguish the gallery's picture IDs from the stage's file digests.
const Kobato = preload("res://formal/ot_kobato_safe_picture.gd")
const BATH := "OT:s04_05d.sob"
const BATH_START := "line-36"
const MIRROR := "OT:s04_05h.sob"
const MIRROR_START := "ot-approx:s04_05h.sob:692"
const MIRROR_RESUME := "ot-approx:s04_05h.sob:4644"
const MIRROR_DIALOGUE := ["line-78", "line-80", "line-82", "line-84", "line-86", "line-88", "line-90", "line-92"]
const HIDDEN := 3
const REFLECTION := 1
const LAST_REFLECTION := 2
const PICTURES := {
	"kob07": [HIDDEN,
		"picture:800x600:7aeaa5a2f326076a96b55cc3871431b44640511dbdc5cfcb7dff39fa09544cd5",
		"98f4537c69682c9ad2bdba8d6417d6c0361a36664c5885308f5f4fdd8ddc7059"],
	"kob07a": [HIDDEN,
		"picture:800x600:69bf9290181e2cbd0ab148e5c3afea5ae442bd08dd79e496ba0ec5a8559bfd04",
		"5d77f751922fc3107bcd6ede79f2b1a379381227c0a3397a7a3f02010b9c995d"],
	"kob07b": [HIDDEN,
		"picture:800x600:a525ad15eab1085f833290a63b65778b8719b14322a78d99252488be4adb9bd9",
		"7352da5958b21767c579d25d0e09ca0853cd14a9b4978919989fd79c722320fe"],
	"kob08": [HIDDEN,
		"picture:800x600:9457f98fdf29652f1e1d982ed9155b9b593748082d7dc8fe4b8df68642ffb893",
		"34162914a25e679503948f45daf3821f9d8ec17d988a8c2d1cb681222606df2e"],
	"kob08a": [HIDDEN,
		"picture:800x600:3057c83bca5fb4e7bb54221fe8b4def4d54cac096c6f8de90a2a17f1361fd7a8",
		"4c4aa8e1973d2ebf1e0176381698e936b8d768aba5f46a616510259fd28dba75"],
	"kob08b": [HIDDEN,
		"picture:800x600:e1d782e72b043734f39af5dbfd61ac9e239b86e09928687fac23b9ccd6353951",
		"14a117311f0b90c99604e8d2da7e2dba467cba488c5802ff29bc9da84c2175a8"],
	"kob09": [REFLECTION,
		"picture:800x600:2ddb0d686976d6b99f10ba3bf8ee294fa7642d398475703839b1425c768741fe",
		"37eaeb08a6d2b74d149692d174aa27d88e01c9bc8eedf04d607b368577668b2d"],
	"kob09a": [REFLECTION,
		"picture:800x600:27d35aa9941aa206636e5fce2a82fd6aa9722988315e2e0a1f19715b78ff7dfb",
		"01c388d1323065e6d37a1dbb81d0271144936874d9268e27e97f7c222399afe7"],
	"kob09b": [REFLECTION,
		"picture:800x600:f58c56d8071484a572d51dacb3d249a4352f7f17d4c447e643b5cb33824bd655",
		"fd7003839c1738921835abbe85da71c711f6319d4bd42ddf88c6f09ec7638dde"],
	"kob09c": [REFLECTION,
		"picture:800x600:3f79933734b105dc33fbd672bf6c99c4cfbdd39081f8dccd29f3fce3325f4dbc",
		"92ec7c11fb7173611cd6c8b03ebebdb787bd5a0bec29c840eb4f96bd37a967d2"],
	"kob10": [LAST_REFLECTION,
		"picture:800x600:42b79373da18b9041c6df8b643c919eff23677a4d5fd227c20803a88ea5dc69c",
		"fea64feef2983b9a98a86f1ed9022d137edaf13b28985d901263d9dec1522c02"],
	"kob23": [HIDDEN,
		"picture:800x600:287415a254bcaa5c1473130e1abd194098b4efd85690b5e9ec5f27391b7269ea",
		"c2ab3aa97b362f57dedbfd59495f29b6219e86a69d5f34611db5c6ea14bdd130"],
	"kob23a": [HIDDEN,
		"picture:800x600:3254edcafb3370fb8b2056febcdd3514e98d7eed45c87453917030395cc95292",
		"137595b2f99f5312a83b3c32fe81b49ee9b40fe8db081b5777600d5993708f73"],
}

# Cover the native instructions as well as the old line/stage bookmarks.
# Both intervals are contiguous. Enter s04_05h before its BGM so the
# skipped chapter does not play a single frame between two screens.
static func bath_interval() -> Dictionary:
	var steps := []
	for slot in range(2, 33):
		steps.append("g08:ot_s04_05d:stage[%d]" % slot)
	var offsets := {
		"native-bgm-": [3184, 11208, 12820, 18564, 18668],
		"ot-approx:s04_05d.sob:": [2332, 2476, 3224, 3264, 3324, 3364, 5392, 5536, 5612, 5652, 5724, 5856, 6472, 6524, 6876,
			7688, 8960, 10824, 11272, 11324, 11396, 11572, 11704, 11776, 11948, 12080,
			12152, 12284, 12416, 12512, 12732, 12860, 12924, 12976, 13448, 13500, 16024,
			16076, 16324, 16376, 16624, 17100, 17512, 17644, 18328, 18392, 18432, 18596,
			18636, 18700],
		"ot-cg-write:s04_05d.sob:": [3288, 5560, 6496, 6900, 7712, 8984, 10848, 11296, 12948, 13472, 16048, 16348,
			16648, 17124],
		"ot.g850:s04_05d.sob:": [2180, 2356, 2776, 3388, 3800, 5416, 6548, 11420, 12536, 13708],
		"line-": [38, 41, 46, 49, 51, 53, 56, 58, 62, 71, 74, 76, 78, 81, 83, 85, 87, 89, 91, 93, 95, 97, 99, 101, 103, 105, 107, 109,
			111, 113, 117, 125, 128, 130, 132, 134, 136, 138, 144, 146, 148, 152, 154, 156,
			158, 160, 162, 164, 166, 170, 172, 174, 176, 178, 180, 182, 184, 186, 188, 190,
			192, 194, 198, 200, 202, 204, 206, 208, 212, 214, 216, 218, 220, 222, 224, 226,
			228, 230, 232, 234, 236, 240, 242, 244, 253, 256, 263, 266, 271, 274, 280, 282,
			290, 292, 296, 298, 303, 305, 308, 310, 312, 314, 316, 318, 320, 322, 324, 326,
			328, 330, 332, 334, 336, 338, 340, 342, 344, 346, 348, 350, 352, 354, 362, 364,
			369, 371, 375, 377, 379, 382, 386, 388, 390, 392, 395, 398, 400, 402, 404, 406,
			408, 410],
		"ot.se:s04_05d.sob:": [2996, 3500, 9564, 11816, 13200, 15928, 15960, 16944, 18480, 18744],
	}
	for prefix: String in offsets:
		for offset: int in offsets[prefix]:
			steps.append(prefix + str(offset))
	return {"ranges":[{"start":BATH_START, "steps":steps,
		"resume":{"source":"OT", "scene":"s04_05h.sob",
			"step":"original-g864-clear-568"}}]}


static func mirror_interval() -> Dictionary:
	# Keep the original G864 reset and BGM 71 before this range. The first
	# autonomous transition after line-92 prepares white, then KOB09.
	var steps := ["g08:ot_s04_05h:bg[0]", "g08:ot_s04_05h:bgm[0]", "g08:ot_s04_05h:stage[0]",
		"ot-cg-write:s04_05h.sob:780", "ot-cg-write:s04_05h.sob:2644"]
	for pc in [756,808,2620,2672]:
		steps.append("ot-approx:s04_05h.sob:%d" % pc)
	# The last exchange has no picture commands. Play the actual lines over
	# the neutral card so line-92 itself authorizes the next transition.
	for line in range(11,48,2) + range(52,78,2):
		steps.append("line-%d" % line)
	return {"ranges":[{"start":MIRROR_START, "steps":steps, "resume":MIRROR_DIALOGUE[0]}]}


static func mirror_dialogue(reference: Dictionary) -> bool:
	return reference.get("source") == "OT" and reference.get("scene") == "s04_05h.sob" \
		and reference.get("step") in MIRROR_DIALOGUE


static func asset_rules() -> Dictionary:
	var result := {}
	for stem: String in PICTURES:
		var rule: Array = PICTURES[stem]
		var digest: String = rule[2]
		result["OT:PIC.LPK/%s.elg" % stem] = rule[0]
		result["res://media/%s/%s.png" % [digest.left(2),digest]] = rule[0]
		result["legacy_game:story_assets/bg__%s.jpg" % stem] = rule[0]
	return result


static func preview_restricted(reference: Dictionary) -> bool:
	# Old JPEGs were certified before these pictures were classified.
	return "%s:%s" % [reference.get("source",""),reference.get("scene","")] in [BATH,MIRROR,Kobato.SCENE]
