extends RefCounted
## Source coordinates in the 800 x 600 composition. Each cast member has
## a neck pivot, mouth, local up axis, lift, roll and shoulder asymmetry.
## Oval arguments are centre, radii, angle in degrees, gain and rigid core.
const Person := preload("res://motion/title/routes/body/person.gd")


static func actors(id: String) -> Array:
	match id:
		"nar13": return _nar13()
		"kob28a": return _kob28a()
		"kob27": return _kob27()
		"mis76": return _mis76()
		"miy01": return _miy01()
		"miy05": return _miy05()
		"hiy10a": return _hiy10a()
		"nar25": return _nar25()
		"hiy09": return _hiy09()
		"ai_36a": return _ai_36a()
		"ai_38": return _ai_38()
		"mis74a": return _mis74a()
	return []


static func _hiy09() -> Array:
	# Her fingers enclose the green bow. The white sleeve and long forearm
	# crossing in front belong to the second actor. Preserve the meeting edge.
	var girl := Person.new(Vector2(297,262), Vector2(279,227), Vector2(-0.71,-0.70), 1.00, 0.96, 0.43)
	girl.skull = [Person.oval(181,187,201,183,24,1,0.68),
		Person.oval(222,205,137,144,13,1,0.72), Person.oval(110,298,88,111,-34,0.67)]
	girl.coat = [Person.oval(293,357,176,149,34), Person.oval(356,380,172,103,36),
		Person.oval(216,374,96,92,32,0.73)]
	girl.limb = [Person.oval(389,310,100,86,34,1,0.67), Person.oval(453,387,99,58,43,0.83),
		Person.oval(382,484,109,83,40,0.38)]
	var overlap := Person.oval(410,278,66,58,31,1,0.38)
	girl.pin = [overlap, Person.oval(145,17,130,44,0,1,0.57)]
	girl.cuts = [Vector4(-1,0.70,-269,67), Vector4(1,-0.90,-221,72)]
	var chef := Person.new(Vector2(446,77), Vector2.ZERO, Vector2(-0.59,-0.81), 0.97, 0.42, -0.35, 0.62)
	chef.coat = [Person.oval(531,95,325,159,28,1,0.64),
		Person.oval(652,122,151,151,20,0.90), Person.oval(350,92,124,90,32,0.86)]
	chef.limb = [Person.oval(414,189,123,67,47,0.82), Person.oval(540,309,196,70,27,0.76),
		Person.oval(665,398,134,76,24,0.49)]
	chef.pin = [overlap, Person.oval(736,452,88,85,0,0.85)]
	chef.cuts = [Vector4(1,-0.69,191,84), Vector4(-1,0,-795,78)]
	return [girl, chef]


static func _ai_36a() -> Array:
	# Perspective follows the diagonal of the wall. The joined edge of the
	# dark school coat and the khaki parka is a common support, not two layers.
	var girl := Person.new(Vector2(326,208), Vector2(389,194), Vector2(0.56,-0.83), 1.04, 1.04, -0.36)
	girl.skull = [Person.oval(425,106,172,164,22,1,0.72),
		Person.oval(414,161,127,114,31,1,0.72), Person.oval(549,76,81,130,24,0.81)]
	girl.coat = [Person.oval(218,259,178,115,-25,1,0.64), Person.oval(130,305,187,112,-31),
		Person.oval(288,265,101,92,20,0.91)]
	girl.limb = [Person.oval(123,358,175,89,-36,0.75)]
	girl.cuts = [Vector4(-0.50,-1,-503,70),Vector4(1,0.95,282,66)]
	girl.pin = [Person.oval(149,111,136,60,-2,1,0.69),Person.oval(525,264,91,64,-8)]
	var boy := Person.new(Vector2(714,304), Vector2.ZERO, Vector2(0.49,-0.87), 0.96, 0.68, 0.35, 0.73)
	boy.skull = [Person.oval(776,205,145,194,19,1,0.58)]
	boy.coat = [Person.oval(537,332,194,114,24,1,0.60),
		Person.oval(471,410,227,138,-16,0.88), Person.oval(681,406,133,103,18,0.91)]
	boy.limb = [Person.oval(250,504,232,97,-22,0.61), Person.oval(663,499,134,117,-26,0.56)]
	boy.cuts = [Vector4(0.50,1,403,78)]
	boy.pin = [Person.oval(351,286,80,54,-38,1,0.43), Person.oval(619,123,57,88,20,1,0.51)]
	return [girl, boy]


static func _ai_38() -> Array:
	# Preserve the tears on the face. The dark green supporting shoulder and
	# the fingers crossing it occupy the lower left, not the navy uniform.
	var girl := Person.new(Vector2(483,431), Vector2(393,395), Vector2(-0.41,-0.91), 1.09, 0.70, 0.42)
	girl.skull = [Person.oval(315,228,355,316,-8,1,0.74),
		Person.oval(358,316,259,205,-12,1,0.75), Person.oval(521,126,156,186,-29,0.66),
		Person.oval(138,300,131,228,-22,0.72)]
	girl.coat = [Person.oval(650,466,221,156,-19,1,0.66), Person.oval(537,506,155,117,-31,0.78)]
	var seam := Person.oval(249,497,125,54,22,1,0.31)
	girl.pin = [seam, Person.oval(680,275,83,60,6,1,0.66)]
	var friend := Person.new(Vector2(109,479), Vector2.ZERO, Vector2(-0.13,-0.99), 0.80, 0.0, -0.23, 0.54)
	friend.coat = [Person.oval(131,534,241,125,17,1,0.59), Person.oval(75,479,108,100,28,0.84)]
	friend.limb = [Person.oval(49,532,95,79,11,0.65)]
	friend.pin = [seam]
	friend.cuts = [Vector4(-0.40,1,318,90)]
	return [girl, friend]


static func _mis74a() -> Array:
	# The sandwich, lips and grasp move as a single unit above the elbows.
	# Below the railing the pleats, knees, wrapper and resting palm stay put.
	var girl := Person.new(Vector2(321,267), Vector2(255,233), Vector2(-0.51,-0.86), 0.94, 1.12, 0.44)
	girl.skull = [Person.oval(229,158,192,169,-22,1,0.67),
		Person.oval(273,260,117,146,-26,1,0.74), Person.oval(279,303,102,94,13,1,0.67),
		Person.oval(279,92,149,79,8,0.83)]
	girl.coat = [Person.oval(381,280,95,120,-19,1,0.57), Person.oval(372,362,105,129,-31,0.88)]
	girl.limb = [Person.oval(261,382,60,105,-18,0.71), Person.oval(377,397,65,95,-36,0.80)]
	girl.cuts = [Vector4(-1,0,-462,55), Vector4(0,-1,-476,85)]
	girl.pin = [Person.oval(113,309,91,70,2,1,0.56), Person.oval(220,444,48,75,-15)]
	var boy := Person.new(Vector2(613,79), Vector2(568,5), Vector2(-0.22,-0.98), 1.00, 0.69, -0.41, 0.65)
	boy.skull = [Person.oval(567,7,144,94,19,1,0.61)]
	boy.coat = [Person.oval(674,163,167,190,-8,1,0.63), Person.oval(671,232,134,158,-4,0.78),
		Person.oval(748,110,107,153,-12,0.84)]
	boy.limb = [Person.oval(573,293,67,159,7,0.81), Person.oval(750,328,97,135,32,0.75)]
	boy.pin = [Person.oval(644,469,162,86,-8,1,0.68), Person.oval(487,260,65,126,-5,1,0.61)]
	boy.cuts = [Vector4(0,-1,-436,90)]
	return [girl, boy]



static func _miy01() -> Array:
	# The left palm cups the cheek; the wrist follows it down to the sleeve.
	# Keep the cigarette case, the diagonal counter and door frame stationary.
	var k := Person.new(Vector2(360,335), Vector2(335,258), Vector2(-0.39,-0.92), 1.10, 0.78, 0.47)
	k.skull = [Person.oval(237,164,245,212,-17,1,0.68),
		Person.oval(311,212,169,145,-9,1,0.77), Person.oval(200,301,148,97,23,1,0.67)]
	k.coat = [Person.oval(492,324,142,159,-26,1,0.64), Person.oval(442,392,208,154,-18),
		Person.oval(255,453,105,139,-20,0.84)]
	k.limb = [Person.oval(252,417,94,160,-8,0.91), Person.oval(616,369,64,144,-24,0.79)]
	k.cuts = [Vector4(-1,0.47,-503,59),Vector4(-0.50,-1,-809,80), Vector4(1,-0.45,-85,63)]
	return [k]


static func _miy05() -> Array:
	# Warm window. A quieter tilt, with a delayed fist on the ribbon.
	var k := Person.new(Vector2(415,424), Vector2(409,335), Vector2(-0.13,-0.99), 1.11, 0.75, -0.36)
	k.skull = [Person.oval(372,181,292,305,4,1,0.70), Person.oval(402,304,188,156,8,1,0.74),
		Person.oval(523,159,122,235,-5,0.81)]
	k.coat = [Person.oval(212,505,189,101,-21,1,0.65), Person.oval(580,459,184,111,10,1,0.63),
		Person.oval(399,479,184,117,-6,0.92)]
	k.limb = [Person.oval(349,555,113,122,13,0.85)]
	k.pin = [Person.oval(704,266,65,205,0,1,0.52),Person.oval(99,302,66,102,3,0.87)]
	k.cuts = [Vector4(-1,0,-679,69)]
	return [k]


static func _hiy10a() -> Array:
	# Leaning into the wind: lift along the diagonal of the coat, not the
	# vertical of the image. The hair pass owns the free end of the scarf.
	var h := Person.new(Vector2(239,221), Vector2(192,190), Vector2(-0.59,-0.81), 0.98, 1.20, -0.41)
	h.skull = [Person.oval(155,153,166,139,37,1,0.63),
		Person.oval(179,170,98,100,26,1,0.72), Person.oval(110,229,74,83,-25,1,0.61)]
	h.coat = [Person.oval(262,259,167,105,-32,1,0.65), Person.oval(334,280,128,113,35,0.94),
		Person.oval(309,183,106,65,-12,0.69), Person.oval(210,353,65,86,-15,0.79)]
	h.limb = [Person.oval(145,357,67,151,-16,0.86), Person.oval(170,446,57,71,-22,0.56),
		Person.oval(462,294,185,60,33,0.77)]
	h.pin = [Person.oval(436,56,135,75,0), Person.oval(641,430,111,72,36)]
	h.cuts = [Vector4(0.50,-1,-381,70)]
	return [h]


static func _nar25() -> Array:
	# The black elastic is held in her mouth. The two hands gathering the
	# ponytail belong to the skull core; from each cuff the delay increases.
	var n := Person.new(Vector2(465,389), Vector2(520,317), Vector2(0.38,-0.93), 1.03, 0.91, 0.47)
	n.skull = [Person.oval(543,186,235,253,20,1,0.69),
		Person.oval(524,284,155,155,12,1,0.77), Person.oval(341,161,123,156,32,1,0.68)]
	n.coat = [Person.oval(504,477,157,108,-14,1,0.69), Person.oval(303,436,129,122,10,0.92),
		Person.oval(442,424,123,101,-14,0.88)]
	n.limb = [Person.oval(309,387,79,213,7,0.86), Person.oval(179,340,83,203,31,0.84),
		Person.oval(90,500,72,95,41,0.45)]
	n.cuts = [Vector4(1,0.44,239,64),Vector4(-1,-0.45,-898,69)]
	return [n]



static func _nar13() -> Array:
	# A close portrait. The lifted knuckle only touches the base of the
	# collar, so its downward return trails the jaw.
	var n := Person.new(Vector2(452,464), Vector2(476,376), Vector2(0.21,-0.98), 1.13, 0.71, -0.39)
	n.skull = [Person.oval(496,216,319,326,14,1,0.71),
		Person.oval(481,333,195,157,9,1,0.77), Person.oval(263,205,177,313,19,0.64)]
	n.coat = [Person.oval(184,497,188,121,-16,1,0.69), Person.oval(618,521,169,112,19,0.97),
		Person.oval(398,492,164,102,4,0.92)]
	n.limb = [Person.oval(405,538,113,111,10,0.94,0.72)]
	n.cuts = [Vector4(1,0,53,60)]
	return [n]


static func _kob28a() -> Array:
	# Her weight rests on two hands wrapped around a single bag handle.
	# The puffed sleeves rise on opposite sides of the diagonal bodice.
	var k := Person.new(Vector2(228,239), Vector2(191,188), Vector2(-0.57,-0.82), 1.00, 1.05, -0.38)
	k.skull = [Person.oval(151,153,159,154,39,1,0.67), Person.oval(183,171,99,105,15,1,0.74),
		Person.oval(176,67,93,82,-11,0.66), Person.oval(89,233,79,111,-16,0.73)]
	k.coat = [Person.oval(259,254,145,87,-33,1,0.66), Person.oval(207,324,69,79,-30),
		Person.oval(303,210,79,82,-16), Person.oval(315,310,111,74,31,0.87)]
	k.limb = [Person.oval(312,374,107,54,24,0.75), Person.oval(370,295,99,43,50,0.79)]
	k.pin = [Person.oval(441,408,112,97,-30,1,0.72), Person.oval(217,423,56,57)]
	k.cuts = [Vector4(-1,0,-435,76), Vector4(0,-1,-429,71)]
	return [k]


static func _kob27() -> Array:
	# Nearly frontal. Shift the two shoulders differently while the cord
	# and the touching knuckles settle together below the chin.
	var k := Person.new(Vector2(400,484), Vector2(410,407), Vector2(-0.025,-1.0), 1.13, 0.69, 0.49)
	k.skull = [Person.oval(388,211,295,337,-3,1,0.68), Person.oval(400,334,221,172,0,1,0.77),
		Person.oval(632,155,156,236,-6,0.72)]
	k.coat = [Person.oval(196,505,156,127,-23,1,0.64), Person.oval(618,489,155,142,18,1,0.61),
		Person.oval(411,513,179,91,0,0.89)]
	k.limb = [Person.oval(402,567,132,83,0,1,0.71)]
	k.cuts = [Vector4(1,0,43,62)]
	return [k]


static func _mis76() -> Array:
	# Keep the entire printed fan and the two gripping hands in one rigid
	# field. The collar and exposed coat rise further, behind that bundle.
	var m := Person.new(Vector2(414,320), Vector2(410,264), Vector2(-0.08,-1.0), 1.07, 0.89, 0.39)
	m.skull = [Person.oval(388,171,214,197,-8,1,0.69),
		Person.oval(408,228,152,119,4,1,0.74), Person.oval(527,243,105,145,-25,0.67)]
	m.coat = [Person.oval(293,360,105,82,-22), Person.oval(535,360,106,81,17),
		Person.oval(418,337,153,80,0,0.87)]
	m.limb = [Person.oval(413,494,272,211,-4,1,0.76), Person.oval(405,394,177,82,6,1,0.70)]
	m.cuts = [Vector4(1,0,108,75),Vector4(-1,0,-685,65)]
	return [m]
