extends RefCounted
## Only player-facing strings are projected. Script IDs, audio, save checks
## and the original order and identities of the offered rows remain intact.

# Three menus let two identities answer separately. In 24_5a all three
# choices deliberately offer the same identity and the same destination.
const CHOICE_CONTEXT := {
	"OTA:24_1b@ota:24_1b:1914": {"row-0": "在学校时", "row-1": "年幼时"},
	"OTA:24_3d@ota:24_3d:1568": {"row-1": "在学校时", "row-2": "年幼时"},
	"OTA:24_4b@ota:24_4b:1708": {"row-1": "在学校时", "row-2": "年幼时"},
}

static var _roman := RegEx.create_from_string(
	"(?i)(?<![a-z0-9_])(?:yo[huo]?ji|yōji|yôji|takashi)(?![a-z0-9_])")


static func name_text(text: String) -> String:
	text = text.replace("汰架示", "鹰志").replace("汰架式", "鹰志").replace("鷹志", "鹰志")
	text = text.replace("小鹰志", "鹰志").replace("洋治", "鹰志")
	text = text.replace("タカシ", "鹰志").replace("ヨージ", "鹰志")
	if text.findn("y") >= 0 or text.findn("t") >= 0:
		text = text.replace("羽田Yō……Takashi", "羽田……羽田鹰志")
		text = _roman.sub(text, "鹰志", true)
		text = text.replace("鹰志（鹰志）", "鹰志").replace("鹰志(鹰志)", "鹰志")
		text = text.replace("鹰志，念 鹰志", "鹰志").replace("鹰志，念鹰志", "鹰志")
	return text


static func title(text: String) -> String:
	return name_text(text)


static func choice(group: String, option: Dictionary) -> String:
	var label := name_text(str(option.get("text", "")))
	var context: String = CHOICE_CONTEXT.get(group, {}).get(option.get("id", ""), "")
	if label == "鹰志" and not context.is_empty():
		return label + "　·　" + context
	return label


static func credit_role(row: Dictionary) -> String:
	# Restrict substitutions in the original OTA cast list to the three
	# character captions. Never transliterate actor or staff names.
	var text: String = row.get("text", "")
	if row.get("kind") == "text":
		match int(row.get("line", -1)):
			94:
				if text == "羽田 鷹志": return "羽田鹰志"
			115:
				if text == "少年ヨージ": return "鹰志（少年）"
			120:
				if text == "青年ヨージ": return "鹰志（青年）"
	return text


static func body(text: String, node_id: String, step: String) -> String:
	# The name has two readings. Preserve the meaning of the exchanges
	# about those readings without introducing a second display name.
	match node_id + "@" + step:
		"OT:s01_03c1.sob@line-20":
			text = text.replace("从“淘汰”、“十字架”、“启示”里各挑一个字，拼成了网名“汰架示”，念起来和鹰志一样。",
				"我这网名，是从“淘汰”、“十字架”、“启示”里各挑一个字拼成的，念起来正好和“鹰志”一样。")
		"OT:s01_08d0.sob@line-189":
			text = text.replace("启示录的示，汰架示君嘛", "启示录的示，连起来念就是鹰志君嘛")
		"OT:s01_08d0.sob@line-268":
			text = text.replace("同班的羽田Ｔ", "同班的羽田鹰志")
		"OT:s01_05b.sob@line-279":
			text = text.replace("鹰志君啊、小鹰志君啊", "鹰志君啊、另一个鹰志君啊")
		"OT:s03_08c1.sob@line-814", "OT:s03_08c2.sob@line-819":
			text = text.replace("鹫介，鹰志，小鹰志，还有鸣", "鹫介，两个鹰志，还有鸣")
		"OT:s04_04a.sob@line-472":
			text = text.replace("羽田鹰志，念 Yōji", "羽田鹰志").replace(
				"这俩字有点儿难，老有人念成 Takashi", "这俩字的念法有点儿特别，老有人按另一种念法来叫我")
		"OT:s04_07c.sob@line-60":
			text = text.replace("羽田鹰志，念 Yōji", "羽田鹰志")
		"OT:s04_07c.sob@line-62":
			text = text.replace("念 Takashi 的那个羽田鹰志", "名字的念法跟我不同的那个羽田鹰志")
		"OT:s04_08a.sob@line-31":
			text = text.replace("我们之中的汰架示", "我们之中在学校念书的那个")
		"OT:s04_08a.sob@line-50":
			text = text.replace("我们之中的小鹰志", "我们之中还是个孩子的那个")
		"OT:s04_09a.sob@line-1151":
			text = text.replace("话说我该报汰架示的名字啊，报了个小鹰志，他怎么可能知道。",
				"话说，在学校里，“鹰志”这名字是另一种念法啊。我刚才那么一报，他怎么可能知道。")
		"OT:s04_11a.sob@line-730":
			text = text.replace("我不是小鹰志，我是——", "‘鹰志’不是刚才那样念的，我是——")
		"OT:s04_19a.sob@line-473":
			text = text.replace("我既不是汰架示", "我既不是从前那个鹰志")
		"OTA:11_2a@line-77":
			text = text.replace("名字念 Yōji 的那个他", "名字跟我写法相同、念法不同的那个他")
		"OTA:11_2a@line-85":
			text = text.replace("羽田鹰志，念 Yōji", "羽田鹰志，名字也照他那样念")
		"OTA:13_4a@line-29":
			text = text.replace("小鹰志和鹰志都已经不在了", "两个鹰志都已经不在了")
		"OTA:14_1a@line-21":
			text = text.replace("小鹰志、迦楼罗、鹰志、", "鹰志、迦楼罗、另一个鹰志、")
		"OTV:M07_01@line-51":
			text = text.replace("户籍上也写羽田鹰志，念Yōji", "户籍上也写羽田鹰志，只是念法不同")
	return name_text(text)


static func summary(text: String) -> String:
	text = text.replace("隼人与鹰志也加入进来", "隼人与另一个鹰志也加入进来")
	text = text.replace("小鹰志对这场分不出胜负的游戏", "年幼时的鹰志对这场分不出胜负的游戏")
	text = text.replace("到了学校又遇见了汰架示的熟人明日香、藏人等。明日香看出眼前的鹰志已不是原来的“汰架示”",
		"到了学校，又遇见了明日香、藏人等人。他们都认识从前的鹰志。明日香看出，眼前的鹰志已不是她熟悉的那个人")
	text = text.replace("得知连小鹰志在内，大家都已“统合”成了眼前的鹰志",
		"得知大家都已“统合”成了眼前的鹰志，连小时候的他也在其中")
	text = text.replace("一心想跟汰架示说说话", "一心想跟从前的鹰志说说话")
	text = text.replace("鹰志以“汰架示”的身份给和马打了电话", "鹰志又以从前在学校里的身份给和马打了电话")
	text = text.replace("在教室里变回了小时候的小鹰志", "在教室里变回了小时候的自己")
	text = text.replace("聊到一半，小鹰志的人格却冒了出来", "聊到一半，鹰志儿时的人格却冒了出来")
	text = text.replace("变回小时候那个小鹰志的鹰志，和小鸠", "鹰志又变回了儿时的自己，和小鸠")
	text = text.replace("让小鹰志把自己关在内心深处的往事", "让年幼的鹰志把自己关在内心深处的往事")
	text = text.replace("也就是名叫“汰架示”的人格", "也就是同样名叫“鹰志”的另一个人格")
	return name_text(text)
