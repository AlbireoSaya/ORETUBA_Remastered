extends RefCounted
## A progress adapter must supply completed main endings only. There is no
## save lookup here. Other route keys and non-boolean flags grant nothing.

const HEROES := ["asuka", "kyo", "hiyoko", "naru", "ai", "kobato", "misaki"]
const NAMES := ["渡来明日香", "山科京", "玉泉日和子", "凤鸣", "香田亚衣", "羽田小鸠", "林田美咲"]
const SCENES := [
	"asu21", "asu20", "miy01", "miy05", "hiy10a", "hiy09", "nar25", "nar13",
	"ai_36a", "ai_38", "kob28a", "kob27", "mis76", "mis74a", "tl2_bg1"
]


static func unlocked(main_endings: Dictionary) -> Array[String]:
	var result: Array[String] = []
	for i in SCENES.size():
		var heroine: String = "kobato" if i == 14 else HEROES[i >> 1]
		var flag: Variant = main_endings.get(heroine)
		if flag is bool and flag:
			result.append(SCENES[i])
	return result
