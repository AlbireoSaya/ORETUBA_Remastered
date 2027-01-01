extends RefCounted
const H = preload("res://formal/ui/h12.gd")
const Sheet = preload("res://system/sheet.gd")
const Bindings = preload("res://system/bindings.gd")
const PAGES := {
	"title":["标题画面","从「开始游戏」进入正文，或在「读取进度」里选择已有档位。","在系统设置的「存档与进度」中切换个人进度与全通关进度。两种进度的存档和收藏分别保留。"],
	"story":["正文阅读","单击推进。长对白分多页显示，读完末页才会进入下一句。快进时单击任意位置的左键或右键即可停止。","侧边菜单可以截图、存档、读取或查看流程图。用对话框上的按钮重听、收藏或查看注释。"],
	"choice":["剧情选项","一至三项居中，四项起在人物两侧分列。序号由左列至右列依次递增。","全通关进度可直接自动选择。我的进度需通关共通第 166 章。定位后自行选章进入。前后选项只回到已到达的位置。"],
	"flow":["流程图","「快速跳转」定位到本条个人线的起点。使用旁边的箭头可以选择其他角色。在共通线与额外剧情中，点击按钮直接选择角色。","用鼠标拖动画布，滚轮上下滚动，按住 Ctrl 滚轮缩放。点击百分比恢复 74%。右下小地图提示当前视野。","点章卡预览跳转确认，悬停静音查看已读画面。章卡旁的问号展开原组选项，绿色勾与红色叉标识已选和未选。","点击攻略模式选择主角。蓝色标识路线建议，金色同时提示未收集的 CG。后日谈提供本故事的好结局提示。","定位当前章跟随阅读位置，最新进度指向该篇的最近记录。切换全通关进度后可展开完整目录。"],
	"prefs":["系统设置","在「重制版功能」中选择攻略目标，或切换立绘与 CG 的动效。","左侧切换分类。Ctrl F 查找设置，点击数值精调，双击滑块恢复默认。对白页可全屏试读。","点击快捷键后按下新按键，Backspace 清除，Esc 取消。按键冲突时可以交换。","切换进度会回到标题。重置偏好会保留存档和阅读进度。"],
	"save":["保存与读取","手动档共有 20 页，每页 6 槽。滚轮或翻页键可切换页面，点击页码直接跳转。","点选格子后可在下方展开详情、保护、收藏、添加备注或删除。保护后不能覆盖或删除。","缩小快速档轮换范围后仍可读取旧档。自动档只供读取。从标题进入时可以继续切换进度前的位置。"],
	"log":["台词日志","可以按角色筛选、搜索台词或只看收藏。点击有语音的台词或扬声器重听，点击爱心收藏。","点击左箭头可跳回该句。用「较早」和「较新」翻页，滚动到最后再向下滚动一次返回正文。"],
	"capture":["截图","可保存完整画面、保留对白或纯净画面。选择航空明信片风格可以为截图添加纸框。","点击预览可查看大图。截图以 PNG 格式保存在系统图片文件夹。"],
	"gallery":["鉴赏模式","按分类查看已解锁的内容。点击缩略图查看原图，在大图上滚轮缩放、拖动平移。","在回想、音乐、影片、语音与结局中浏览对应内容。未解锁的项目暂时无法播放。"],
	"shelf":["结局鉴赏","重温结局时，单击鼠标右键可跳过片尾，进入结尾画面。","每条个人线通关后，可在这里重温她的结局。"],
	"end":["结局","等待画面显影，点击继续。在结局之后选择下一项操作。","可以回到标题，或进入已开放的篇目与鉴赏。"]
}


static func open(host: Control,page: String,values: Dictionary) -> void:
	var key: String = {"load":"save","storage":"save","config":"prefs","settings":"prefs","shot":"capture","backlog":"log","album":"gallery","route":"flow","grand":"end"}.get(page,page)
	var rows: Array = PAGES.get(key,PAGES.story)
	var detail := PackedStringArray()
	for i in range(1,rows.size()):
		detail.append(rows[i])
	if key=="story" and values.has("bindings"):
		var keyboard: Array = values.bindings.keyboard
		detail.append("日志 %s　　设置 %s　　快捷菜单 %s" % [Bindings.describe("keyboard",keyboard[6]),Bindings.describe("keyboard",keyboard[13]),Bindings.describe("keyboard",keyboard[18])])
	# The settings page has four rows, including the progress reset notice.
	var panel = Sheet.create(host,"操作帮助","","",Callable(),728 if detail.size() > 3 else 596,"How to play")
	var section: Label = panel.label(rows[0],Rect2(40,106,638,49),28)
	section.add_theme_color_override("font_color",H.RED)
	var area: Label = panel.card.get_node("Body")
	var stride := 91 if key=="flow" else 109
	var top := 167
	for i in detail.size():
		var y := top + i*stride
		var number: Label = panel.label("%02d" % (i+1),Rect2(41,y,49,37),25)
		H.font(number,25,H.RED,"roman")
		var line: Label = panel.label("",Rect2(96,y,579,stride-8),20)
		line.name = "Instruction%d" % (i+1)
		H.font(line,18 if key=="flow" else 20,H.INK,"sans")
		line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		line.vertical_alignment = VERTICAL_ALIGNMENT_TOP
		line.add_theme_constant_override("line_spacing",3)
		line.text = detail[i]
		line.set_meta("help_row",true)
	area.hide()
