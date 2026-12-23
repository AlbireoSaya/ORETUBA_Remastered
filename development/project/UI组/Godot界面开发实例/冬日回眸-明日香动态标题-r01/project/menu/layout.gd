extends RefCounted

# All positions are on the 1440 x 1080 title canvas, indexed by the director.
# The double logo is anchored at the first mark's top left; z is the scale.
# Match the centre of the four-character labels (x = 1305.5), excluding the star.
const ABOVE_MENU := Vector3(1184, 330, 0.75)
const BRAND := [
	ABOVE_MENU,              # asu21
	Vector3(35, 30, 1.0),     # asu20  original winter title
	ABOVE_MENU,              # miy01
	ABOVE_MENU,              # miy05
	ABOVE_MENU,              # hiy10a
	Vector3(916, 34, 0.75),   # hiy09  open upper right
	Vector3(30, 40, 0.80),    # nar25  the door beside the lifted hands
	Vector3(28, 28, 0.80),    # nar13  above the eyes
	Vector3(30, 30, 0.71),    # ai_36a wall to the left of the head
	ABOVE_MENU,              # ai_38
	Vector3(23, 837, 0.75),   # kob28a door frame below the face
	ABOVE_MENU,              # kob27
	ABOVE_MENU,              # mis76
	Vector3(830, 943, 0.86),  # mis74a below both hands
	Vector3(35, 30, 1.0),     # tl2_bg1 sealed r46 layout
]
const STACKED := [0, 2, 3, 4, 6, 9, 10, 11, 12]
const RIGHT_PANEL := [0, 2, 4, 5, 9, 10, 11, 12, 13]
const LEFT_MENU := [5, 13] # Foreground hands occupy the lower right.
const LOW_MENU := [6, 7, 8, 13]
const SHORT_RULE := [6, 7, 13] # Leave the near eye and the hand holding the bread clear.
const INSET := {8: 105.0} # Move away from the companion's ear.


static func panel_right(index: int) -> bool:
	return index in RIGHT_PANEL
