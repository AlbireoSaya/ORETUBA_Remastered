extends RefCounted
## Optional reading aids keyed by original script references. Never write them
## into the line, history, save summary, or manuscript.
const BOKU := "OT/s01_01a.sob/line-17"
const NOTES := {
	"OT/s01_01a.sob/line-17": "「僕」和「俺」都能译成“我”。鹰志小时候，伙伴们觉得用「僕」自称太乖，用「俺」听起来更像大孩子。",
	"OT/s01_04o.sob/line-8": "けり（keri）和ける（keru）是古日语里同一个词的两种形式。两人在讨论该用哪一种收尾。",
	"OT/s01_04o.sob/line-10": "ぞ（zo）在这里起强调作用。古日语里，前面用了它，后面就常用连体形收尾。",
	"OT/s01_06b.sob/line-33": "松饼读作 pankēki。日语里，面包叫 pan，平底锅叫 furaipan，听起来都有个 pan。",
	"OT/s01_06b.sob/line-45": "食パン读作 shokupan，指切片面包。两人在猜，为什么得特意加一个“食”字。",
	"OT/s03_15b.sob/line-265": "ゲ读 ge。用电话给寻呼机发消息，得对着表把假名逐个换成数字。",
	"OT/s03_15b.sob/line-271": "ン是鼻音 n。这里在按对照表逐字输入。",
	"OT/s03_15b.sob/line-291": "キ读 ki。听见按键的数字，她就能反推出他打的字。",
	"OT/s03_15b.sob/line-295": "デ读 de。她还在照着数字解码。",
	"OT/s03_15b.sob/line-299": "ガ读 ga。她又念出了他刚按的字。",
	"OT/s03_15b.sob/line-319": "ゲンキデガンバレ读 genki de ganbare，意思是“保重，加油”。",
	"OT/s03_15h.sob/line-471": "后半段读 hama yori。日语里，写在名字后面的 yori 可以用来落款。",
	"OT/s03_15h.sob/line-483": "“母亲”读 haha，“妈妈”读 mama。各取一个音，拼在一起就成了 hama。",
	"OT/s03_15h.sob/line-487": "把落款的几个音连起来念，恰好像个叫“滨赖”的人名。",
	"OT/s03_16a.sob/line-421": "ア读 a，在这张假名对照表上排第一。",
	"OT/s03_16a.sob/line-433": "“我爱你”和“想见你”在日语里分别读 aishiteru 和 aitai。英语的 I 用假名写也读 ai。",
	"OT/s03_16a.sob/line-441": "イ读 i，接在ア后面，合起来就是 ai。",
	"OT/s03_16a.sob/line-489": "アキタサヨナラ读 akita sayonara。后半句是“再见”。",
	"OT/s03_16a.sob/line-519": "“腻了”和地名“秋田”都读 akita。只写假名时，两种意思看起来完全一样。",
	"Prelude/p04_02b.sob/prelude:p04_02b.sob:text:9936:0": "这是飞车党爱用的谐音写法。“丽心愚”念作 racing，“魅麓母杀”听着像“弥勒菩萨”，“夜露死苦”就是“请多关照”。",
	"Prelude/p04_02b.sob/prelude:p04_02b.sob:text:11252:0": "“荒鬼灿陀阿”也是借汉字拼声音，念出来像“亚历山大”。",
	"Prelude/staff.sob/pc:6440": "“々”表示重复前一个汉字。“佐々”就是“佐佐”，这里保留演职员的原署名。"
}

static func key(ref:Dictionary) -> String:
	return "%s/%s/%s" % [ref.get("source",""),ref.get("scene",""),ref.get("step","")]

static func lookup(ref:Dictionary,source_note:Variant) -> String:
	if source_note is String and not source_note.strip_edges().is_empty():
		return source_note
	return NOTES.get(key(ref),"")
