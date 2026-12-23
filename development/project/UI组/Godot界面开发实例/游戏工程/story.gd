extends RefCounted

const OPENING: Array[Dictionary] = [
	{
		"text": "放学后的柳木原，天桥上连风都有自己的路线。我在楼梯口站了一会儿，还是没决定往哪边走。",
		"portrait": "asuka",
	},
	{
		"speaker": "渡来明日香",
		"text": "怎么了，发什么呆？一起回家吧。",
		"voice": "voice_a",
	},
	{
		"speaker": "我",
		"text": "你每天都走站前那条路，不腻吗？",
	},
	{
		"speaker": "渡来明日香",
		"text": "腻啊。不过走旧街的话，就赶不上站前最后一炉烤红薯了。",
		"portrait": "asuka_smile",
	},
	{
		"text": "天桥下，一辆巴士拐进了旧街。她顺着车尾的红灯望过去，没有先下楼。",
	},
	{
		"speaker": "渡来明日香",
		"text": "今天你带路吧。走错了的话，就当我们本来想去那儿。",
		"portrait": "asuka",
	},
]

const ROUTE_ORDER: Array[String] = ["alley", "station"]

const ROUTES := {
	"alley": {
		"choice": "往旧街绕一圈",
		"ending": "风先到的地方",
		"lines": [
			{
				"speaker": "我",
				"text": "好，今天走旧街。",
			},
			{
				"speaker": "渡来明日香",
				"text": "真的？太好了。好——那就走吧。",
				"portrait": "asuka_smile",
				"voice": "voice_b",
			},
			{
				"text": "旧街比想象中短。尽头有个挂蓝布帘的小铺，一家人刚把门口的花盆收进去。",
			},
			{
				"speaker": "渡来明日香",
				"text": "你看，那盆花的叶子往哪边倒？下次迷路了就跟着风走。",
				"portrait": "asuka",
			},
			{
				"speaker": "我",
				"text": "那也得先约好。万一风明天不来呢？",
			},
			{
				"text": "「放学后，天桥见。」她边说边往前跑。我抬起头，才发现这条旧街也通向车站。",
				"portrait": "asuka_smile",
			},
		],
	},
	"station": {
		"choice": "走平常的站前那条路",
		"ending": "平常那条路",
		"lines": [
			{
				"speaker": "我",
				"text": "去站前吧。兴许还能赶上最后一炉。",
			},
			{
				"speaker": "渡来明日香",
				"text": "好啊。要是剩下最后一个，大的那半归我。",
				"portrait": "asuka_smile",
			},
			{
				"text": "炉子里果然只剩一个。老板帮我们掰开，热气全被风吹到了我这边。",
			},
			{
				"speaker": "渡来明日香",
				"text": "烫不烫？你先拿着，等会儿我们换。",
				"portrait": "asuka",
			},
			{
				"text": "车进站时，我们已经吃完了。她把两只纸袋叠在一起，说下次也在天桥等我。",
				"portrait": "asuka_smile",
			},
		],
	},
}
