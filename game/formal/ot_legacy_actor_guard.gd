extends RefCounted
## OT calls with no corresponding change to the original visible page.
## A protected call is identified by both its retired instruction and every
## live actor on that page. The old path remains available on missing art.
const Pictures := preload("res://formal/ot_picture_calls.gd")
const Transition := preload("res://formal/ot_approx_transition_adapter.gd")
const Store := preload("res://formal/unified_picture_store.gd")
const Mapped := preload("res://formal/pc_native_portrait_texture.gd")

# Old call = page, type, slot, operation, pose, rect, z, family.
# Actor = pose, original site, use ID, role, native box, drawn left, z,
# and drawn top for the two vertically moved CIN strips. Unmatched moves
# still use the production path. In particular the genuine motions in
# s01_02b and s01_04i are not inferred from legacy target coordinates.
# s04_06l switches to an empty BG65 at +2840. s04_22b does not clear
# LR201B/SAK01 until +6192, after the line at +6092 has finished.
const CALLS := {
	"g08:ot_s02_09a:stage[88]": ["s02_09a-28260", "remove", 2],
	"g08:ot_s01_04g:stage[5]": ["s01_04g-2628", "show", 0, "chr_add", "mas01", [562, 34, 797, 1046], 10, "mas"],
	"g08:ot_s01_04g:stage[6]": ["s01_04g-2628", "show", 0, "chr_add", "mas01a", [562, 34, 797, 1046], 10, "mas"],
	"g08:ot_s01_04i:stage[16]": ["s01_04i-6264", "show", 1, "chr_add", "mas01", [562, 34, 797, 1046], 10, "mas"],
	"g08:ot_s03_03a:stage[25]": ["s03_03a-9276", "show", 1, "chr_add", "ari01", [166, 243, 675, 837], 10, "ari"],
	"g08:ot_s03_17a:stage[11]": ["s03_17a-3816", "show", 0, "chr_add", "nar06h", [204, 119, 599, 961], 10, "nar"],
	"g08:ot_s03_17a:stage[12]": ["s03_17a-3816", "show", 0, "chr_expr", "nar06h", [204, 119, 599, 961], 10, "nar"],
	"g08:ot_s03_17a:stage[41]": ["s03_17a-7992", "show", 0, "chr_add", "nar06m", [204, 119, 599, 961], 10, "nar"],
	"g08:ot_s03_17a:stage[82]": ["s03_17a-16924", "show", 0, "chr_add", "nar06e", [660, 119, 599, 961], 10, "nar"],
	"g08:ot_s03_17a:stage[90]": ["s03_17a-19052", "show", 0, "chr_add", "nar06h", [660, 119, 599, 961], 10, "nar"],
	"g08:ot_s03_17a:stage[96]": ["s03_17a-21016", "show", 0, "chr_expr", "nar06l", [653, 119, 614, 961], 16, "nar"],
	"g08:ot_s03_21a:stage[14]": ["s03_21a-9780", "show", 0, "chr_add", "nar04f", [614, 131, 691, 949], 10, "nar"],
	"g08:ot_s03_21a:stage[15]": ["s03_21a-9780", "show", 0, "chr_add", "nar04g", [674, 131, 572, 949], 10, "nar"],
	"g08:ot_s03_21a:stage[59]": ["s03_21a-20592", "show", 0, "chr_add", "nar04g", [674, 131, 572, 949], 10, "nar"],
	"g08:ot_s03_21a:stage[61]": ["s03_21a-21496", "show", 0, "chr_add", "nar04j", [676, 131, 569, 949], 10, "nar"],
	"g08:ot_s03_21a:stage[64]": ["s03_21a-29528", "show", 0, "chr_add", "nar04i", [676, 131, 569, 949], 10, "nar"],
	"g08:ot_s03_21a:stage[71]": ["s03_21a-30940", "show", 0, "chr_add", "nar04j", [676, 131, 569, 949], 10, "nar"],
	"g08:ot_s03_21a:stage[72]": ["s03_21a-30940", "show", 0, "chr_add", "nar04", [676, 131, 569, 949], 10, "nar"],
	"g08:ot_s03_21a:stage[76]": ["s03_21a-32572", "show", 0, "chr_add", "nar04g", [674, 131, 572, 949], 10, "nar"],
	"g08:ot_s03_21a:stage[81]": ["s03_21a-33360", "show", 0, "chr_add", "nar04", [676, 131, 569, 949], 10, "nar"],
	"g08:ot_s03_21a:stage[82]": ["s03_21a-33360", "show", 0, "chr_expr", "nar04", [676, 131, 569, 949], 10, "nar"],
	"g08:ot_s03_21a:stage[83]": ["s03_21a-34000", "show", 0, "chr_add", "nar04j", [676, 131, 569, 949], 10, "nar"],
	"g08:ot_s03_21a:stage[93]": ["s03_21a-38828", "show", 0, "chr_add", "nar04", [676, 131, 569, 949], 11, "nar"],
	"g08:ot_s03_21a:stage[94]": ["s03_21a-38828", "show", 0, "chr_add", "nar04i", [676, 131, 569, 949], 11, "nar"],
	"g08:ot_s03_21a:stage[96]": ["s03_21a-40752", "show", 0, "chr_add", "nar04i", [676, 131, 569, 949], 11, "nar"],
	"g08:ot_s03_22a:stage[26]": ["s03_22a-10032", "show", 0, "chr_add", "ai_01", [634, 41, 652, 1039], 10, "ai"],
	"g08:ot_s04_06l:stage[11]": ["s04_06l-2840", "show", 1, "chr_add", "miy05b", [1773, -101, 954, 1181], 12, "miy"],
	"g08:ot_s04_06l:stage[12]": ["s04_06l-2840", "show", 1, "chr_expr", "miy05b", [1773, -101, 954, 1181], 12, "miy"],
	"g08:ot_s04_06l:stage[13]": ["s04_06l-2840", "show", 0, "chr_add", "asu05b", [1845, 63, 810, 1017], 11, "asu"],
	"g08:ot_s04_06l:stage[14]": ["s04_06l-2840", "z", 1, 12],
	"g08:ot_s04_06l:stage[15]": ["s04_06l-2840", "z", 0, 11],
	"g08:ot_s04_06l:stage[16]": ["s04_06l-2840", "show", 0, "chr_expr", "asu05b", [1845, 63, 810, 1017], 11, "asu"],
	"g08:ot_s04_06l:stage[17]": ["s04_06l-2840", "z", 1, 13],
	"g08:ot_s04_06l:stage[18]": ["s04_06l-2840", "z", 0, 12],
	"g08:ot_s04_06l:stage[19]": ["s04_06l-2840", "show", 1, "chr_expr", "miy05b", [1773, -101, 954, 1181], 13, "miy"],
	"g08:ot_s04_06l:stage[20]": ["s04_06l-2840", "show", 0, "chr_expr", "asu05b", [1845, 63, 810, 1017], 12, "asu"],
	"g08:ot_s04_22b:stage[15]": ["s04_22b-4804", "remove", -1],
	"g08:ot_s04_22b:stage[16]": ["s04_22b-4804", "show", 3, "chr_add", "ban01c", [1158, 383, 517, 697], 10, "ban"],
	"g08:ot_s04_22b:stage[17]": ["s04_22b-4804", "show", 4, "chr_add", "chi01h", [201, 377, 606, 703], 10, "chi"],
	"g08:ot_s03_19a:stage[25]": ["s03_19a-8836", "move", 0, [824, 919]],
	"g08:ot_s01_02c:stage[19]": ["s01_02c-9288", "move", 0, [1011, 63]],
	"g08:ot_s01_02c:stage[22]": ["s01_02c-10304", "remove", 2],
	"g08:ot_s01_02c:stage[31]": ["s01_02c-12340", "move", 1, [1035, 63]],
	"g08:ot_s03_17a:stage[48]": ["s03_17a-7992-solo", "move", 0, [660, 321]],
	"g08:ot_s03_17a:stage[69]": ["s03_17a-14436", "move", 0, [660, 119]],
	"g08:ot_s03_21a:stage[63]": ["s03_21a-28024", "remove", -1],
	"g08:ot_s03_21a:stage[69]": ["s03_21a-30060", "remove", -1],
	"g08:ot_s03_21a:stage[100]": ["s03_21a-42236", "remove", -1],
	"g08:ot_s01_02e:stage[26]": ["s01_02e-10008", "remove", -1],
	"g08:ot_s03_06e1:stage[130]": ["s03_06e1-35524", "remove", -1],
	"g08:ot_s03_06e2:stage[135]": ["s03_06e2-37772", "remove", -1],
	"g08:ot_s03_12b:stage[20]": ["s03_12b-5692", "remove", 2],
	"g08:ot_s03_14d:stage[123]": ["s03_14d-41536", "remove", 2],
	"g08:ot_s04_03a:stage[40]": ["s04_03a-20752", "remove", -1],
	"g08:ot_s04_05a:stage[30]": ["s04_05a-21388", "remove", -1],
	"g08:ot_s04_19b:stage[75]": ["s04_19b-15400", "remove", -1],
}
const PAGES := {
	"s02_09a-28260": {"0":["hiy01i", 28260, 22642, "portrait_pose", [207, 19, 395, 581], 207, 20]},
	"s01_04g-2628": {"0":["mas01c", 2628, 7017, "portrait_pose", [179, 19, 443, 581], 179, 20]},
	"s01_04i-6264": {"1":["mas01", 6264, 7304, "portrait_pose", [179, 19, 443, 581], 179, 20]},
	"s03_03a-9276": {"0":["mar01c", 9276, 29689, "portrait_pose", [200, -48, 449, 648], 400, 20], "1":["ari01", 9112, 29687, "portrait_pose", [206, 135, 375, 465], 6, 19]},
	"s03_17a-3816": {"0":["nar06d", 3816, 42692, "portrait_set", [199, 66, 333, 534], -1, 19], "1":["har02h", 3948, 42693, "portrait_set", [169, 24, 410, 577], 369, 20]},
	"s03_17a-7992": {"0":["nar06d", 7992, 42734, "portrait_set", [199, 66, 333, 534], -1, 19], "1":["har02b", 8876, 42739, "portrait_pose", [169, 24, 410, 577], 369, 20]},
	"s03_17a-16924": {"0":["nar06h", 16924, 42788, "portrait_pose", [199, 66, 333, 534], 199, 20]},
	"s03_17a-19052": {"0":["nar06h", 19052, 42798, "portrait_pose", [199, 66, 333, 534], 199, 20]},
	"s03_17a-21016": {"0":["nar06c", 21016, 42806, "portrait_pose", [199, 66, 333, 534], 199, 20]},
	"s03_21a-9780": {"0":["nar04", 9780, 43582, "portrait_pose", [232, 73, 316, 527], 232, 20]},
	"s03_21a-20592": {"0":["nar04n", 20592, 43637, "portrait_set", [155, 50, 484, 550], 155, 20]},
	"s03_21a-21496": {"0":["nar04g", 21496, 43639, "portrait_pose", [232, 73, 318, 527], 232, 20]},
	"s03_21a-29528": {"0":["nar04j", 29528, 43673, "portrait_pose", [232, 73, 316, 527], 232, 20]},
	"s03_21a-30940": {"0":["nar04m", 30940, 43679, "portrait_pose", [155, 50, 484, 550], 155, 20]},
	"s03_21a-32572": {"0":["nar04g", 32572, 43684, "portrait_pose", [232, 73, 318, 527], 232, 20]},
	"s03_21a-33360": {"0":["nar04h", 33360, 43687, "portrait_pose", [232, 73, 316, 527], 232, 20]},
	"s03_21a-34000": {"0":["nar04m", 34000, 43690, "portrait_set", [155, 50, 484, 550], 155, 20]},
	"s03_21a-38828": {"0":["nar04d", 38828, 43718, "portrait_pose", [232, 73, 316, 527], 232, 20]},
	"s03_21a-40752": {"0":["nar04g", 40752, 43728, "portrait_pose", [232, 73, 318, 527], 232, 20]},
	"s03_22a-10032": {"0":["ai_01c", 10032, 44140, "portrait_pose", [233, 23, 326, 577], 233, 20]},
	"s04_06l-2840": {},
	"s04_22b-4804": {"0":["lr201b", 4804, 56701, "portrait_pose", [152, -5, 536, 612], 402, 19], "1":["sak01", 5680, 56705, "portrait_set", [170, 26, 417, 574], -80, 20]},
	"s03_19a-8836": {"0":["nar06h", 8836, 43220, "portrait_set", [199, 66, 333, 534], 199, 20]},
	"s01_02c-9288": {"0":["asu05e", 9288, 5552, "portrait_pose", [201, 35, 450, 565], 201, 20]},
	"s01_02c-10304": {"0":["asu05h", 10304, 5563, "portrait_pose", [201, 35, 450, 565], 201, 20]},
	"s01_02c-12340": {"0":["asu05c", 12340, 5579, "portrait_set", [201, 35, 450, 565], 201, 15]},
	"s03_17a-7992-solo": {"0":["nar06d", 7992, 42734, "portrait_set", [199, 66, 333, 534], 199, 19]},
	"s03_17a-14436": {"0":["nar06m", 14436, 42770, "portrait_pose", [199, 66, 333, 534], 199, 20]},
	"s03_21a-28024": {"0":["nar04", 28024, 43666, "portrait_pose", [232, 73, 316, 527], 232, 20]},
	"s03_21a-30060": {"0":["nar04h", 30060, 43675, "portrait_pose", [232, 73, 316, 527], 232, 20]},
	"s03_21a-42236": {"0":["nar04e", 42236, 43738, "portrait_pose", [232, 73, 316, 527], 232, 20]},
	"s01_02e-10008": {"0":["asu05m", 10008, 5749, "portrait_pose", [201, 35, 450, 565], 201, 20]},
	"s03_06e1-35524": {"1":["sak01", 35524, 33250, "portrait_pose", [170, 26, 417, 574], 170, 20]},
	"s03_06e2-37772": {"1":["sak01", 37772, 33464, "portrait_pose", [170, 26, 417, 574], 170, 20]},
	"s03_12b-5692": {"0":["har02j", 5692, 38084, "portrait_pose", [169, 24, 410, 577], 369, 20], "1":["nar01i", 4924, 38078, "portrait_pose", [199, 66, 333, 534], -1, 19]},
	"s03_14d-41536": {"0":["kur02b", 41536, 40766, "portrait_pose", [219, 19, 330, 581], 219, 20]},
	"s04_03a-20752": {"3":["cin152a", 20752, 47684, "portrait_set", [0, 200, 800, 200], 0, 20, 350], "4":["cin153a", 20348, 47682, "portrait_set", [0, 200, 800, 200], 0, 19, 50]},
	"s04_05a-21388": {"0":["cin048", 21388, 49590, "portrait_set", [188, 143, 424, 314], 188, 20]},
	"s04_19b-15400": {"0":["lr201a", 15400, 55458, "portrait_set", [152, -5, 536, 612], 152, 18], "1":["chi01c", 15856, 55460, "portrait_pose", [171, -14, 517, 614], -79, 19], "2":["ban01a", 16112, 55462, "portrait_pose", [165, 5, 441, 595], 415, 20]},
}
const GEOMETRY := {
	"hiy01i": {"base_size":[711, 1046], "composition":"replace_rgba_without_alpha_blend", "coordinate_space":"accepted_master_local", "native_bindings":{"elg_bpp":32, "elg_offset_x":207, "elg_offset_y":19, "elg_type":1}, "native_origin":[207, 19], "native_size":[395, 581], "patch_rect":[235, 218, 443, 357], "raster_size":[711, 1046], "texture_scale":[1.8, 1.8003442340791738]},
	"ai_01c": {"native_bindings":{"elg_bpp":32, "elg_offset_x":233, "elg_offset_y":23, "elg_type":1}, "native_origin":[233, 23], "native_size":[326, 577], "raster_size":[1956, 3462], "texture_scale":[6.0, 6.0]},
	"ari01": {"native_bindings":{"elg_bpp":32, "elg_offset_x":206, "elg_offset_y":135, "elg_type":1}, "native_origin":[206, 135], "native_size":[375, 465], "raster_size":[375, 465]},
	"asu05c": {"base_size":[810, 1017], "composition":"replace_rgba_without_alpha_blend", "coordinate_space":"accepted_master_local", "native_bindings":{"elg_bpp":32, "elg_offset_x":201, "elg_offset_y":35, "elg_type":1}, "native_origin":[201, 35], "native_size":[450, 565], "patch_rect":[249, 213, 456, 344], "raster_size":[810, 1017], "texture_scale":[1.8, 1.8]},
	"asu05e": {"base_size":[810, 1017], "composition":"replace_rgba_without_alpha_blend", "coordinate_space":"accepted_master_local", "native_bindings":{"elg_bpp":32, "elg_offset_x":201, "elg_offset_y":35, "elg_type":1}, "native_origin":[201, 35], "native_size":[450, 565], "patch_rect":[250, 197, 454, 339], "raster_size":[810, 1017], "texture_scale":[1.8, 1.8]},
	"asu05h": {"base_size":[810, 1017], "composition":"replace_rgba_without_alpha_blend", "coordinate_space":"accepted_master_local", "native_bindings":{"elg_bpp":32, "elg_offset_x":201, "elg_offset_y":35, "elg_type":1}, "native_origin":[201, 35], "native_size":[450, 565], "patch_rect":[275, 235, 438, 344], "raster_size":[810, 1017], "texture_scale":[1.8, 1.8]},
	"asu05m": {"base_size":[810, 1017], "composition":"replace_rgba_without_alpha_blend", "coordinate_space":"accepted_master_local", "native_bindings":{"elg_bpp":32, "elg_offset_x":201, "elg_offset_y":35, "elg_type":1}, "native_origin":[201, 35], "native_size":[450, 565], "patch_rect":[249, 217, 456, 342], "raster_size":[810, 1017], "texture_scale":[1.8, 1.8]},
	"ban01a": {"native_bindings":{"elg_bpp":32, "elg_offset_x":165, "elg_offset_y":5, "elg_type":1}, "native_origin":[165, 5], "native_size":[441, 595], "raster_size":[441, 595]},
	"chi01c": {"native_bindings":{"elg_bpp":32, "elg_offset_x":171, "elg_offset_y":-14, "elg_type":1}, "native_origin":[171, -14], "native_size":[517, 614], "raster_size":[517, 614]},
	"cin048": {"native_anchor_policy":"original_use_context", "native_bindings":{"elg_bpp":32, "elg_offset_x":188, "elg_offset_y":143, "elg_type":1}, "native_origin":[188, 143], "native_size":[424, 314], "raster_size":[848, 628], "texture_scale":[2.0, 2.0]},
	"cin152a": {"native_anchor_policy":"original_use_context", "native_bindings":{"elg_bpp":32, "elg_offset_x":0, "elg_offset_y":200, "elg_type":1}, "native_origin":[0, 200], "native_size":[800, 200], "raster_size":[1440, 360], "texture_scale":[1.8, 1.8]},
	"cin153a": {"native_anchor_policy":"original_use_context", "native_bindings":{"elg_bpp":32, "elg_offset_x":0, "elg_offset_y":200, "elg_type":1}, "native_origin":[0, 200], "native_size":[800, 200], "raster_size":[1440, 360], "texture_scale":[1.8, 1.8]},
	"har02b": {"base_size":[738, 1039], "composition":"replace_rgba_without_alpha_blend", "coordinate_space":"accepted_master_local", "native_bindings":{"elg_bpp":32, "elg_offset_x":169, "elg_offset_y":24, "elg_type":1}, "native_origin":[169, 24], "native_size":[410, 577], "patch_rect":[304, 183, 519, 334], "raster_size":[738, 1039], "texture_scale":[1.8, 1.800693240901213]},
	"har02h": {"base_size":[738, 1039], "composition":"replace_rgba_without_alpha_blend", "coordinate_space":"accepted_master_local", "native_bindings":{"elg_bpp":32, "elg_offset_x":169, "elg_offset_y":24, "elg_type":1}, "native_origin":[169, 24], "native_size":[410, 577], "patch_rect":[295, 179, 526, 333], "raster_size":[738, 1039], "texture_scale":[1.8, 1.800693240901213]},
	"har02j": {"base_size":[738, 1039], "composition":"replace_rgba_without_alpha_blend", "coordinate_space":"accepted_master_local", "native_bindings":{"elg_bpp":32, "elg_offset_x":169, "elg_offset_y":24, "elg_type":1}, "native_origin":[169, 24], "native_size":[410, 577], "patch_rect":[304, 183, 527, 333], "raster_size":[738, 1039], "texture_scale":[1.8, 1.800693240901213]},
	"kur02b": {"base_size":[594, 1046], "composition":"replace_rgba_without_alpha_blend", "coordinate_space":"accepted_master_local", "native_bindings":{"elg_bpp":32, "elg_offset_x":219, "elg_offset_y":19, "elg_type":1}, "native_origin":[219, 19], "native_size":[330, 581], "patch_rect":[223, 174, 413, 319], "raster_size":[594, 1046], "texture_scale":[1.8, 1.8003442340791738]},
	"lr201a": {"native_bindings":{"elg_bpp":32, "elg_offset_x":152, "elg_offset_y":-5, "elg_type":1}, "native_origin":[152, -5], "native_size":[536, 612], "raster_size":[536, 612]},
	"lr201b": {"native_bindings":{"elg_bpp":32, "elg_offset_x":152, "elg_offset_y":-5, "elg_type":1}, "native_origin":[152, -5], "native_size":[536, 612], "raster_size":[536, 612]},
	"mar01c": {"native_bindings":{"elg_bpp":32, "elg_offset_x":200, "elg_offset_y":-48, "elg_type":1}, "native_origin":[200, -48], "native_size":[449, 648], "raster_size":[449, 648]},
	"mas01": {"native_bindings":{"elg_bpp":32, "elg_offset_x":179, "elg_offset_y":19, "elg_type":1}, "native_origin":[179, 19], "native_size":[443, 581], "raster_size":[443, 581]},
	"mas01c": {"native_bindings":{"elg_bpp":32, "elg_offset_x":179, "elg_offset_y":19, "elg_type":1}, "native_origin":[179, 19], "native_size":[443, 581], "raster_size":[443, 581]},
	"nar01i": {"native_bindings":{"elg_bpp":32, "elg_offset_x":199, "elg_offset_y":66, "elg_type":1}, "native_origin":[199, 66], "native_size":[333, 534], "raster_size":[333, 534]},
	"nar04": {"native_bindings":{"elg_bpp":32, "elg_offset_x":232, "elg_offset_y":73, "elg_type":1}, "native_origin":[232, 73], "native_size":[316, 527], "raster_size":[316, 527]},
	"nar04d": {"native_bindings":{"elg_bpp":32, "elg_offset_x":232, "elg_offset_y":73, "elg_type":1}, "native_origin":[232, 73], "native_size":[316, 527], "raster_size":[316, 527]},
	"nar04e": {"native_bindings":{"elg_bpp":32, "elg_offset_x":232, "elg_offset_y":73, "elg_type":1}, "native_origin":[232, 73], "native_size":[316, 527], "raster_size":[316, 527]},
	"nar04g": {"native_bindings":{"elg_bpp":32, "elg_offset_x":232, "elg_offset_y":73, "elg_type":1}, "native_origin":[232, 73], "native_size":[318, 527], "raster_size":[318, 527]},
	"nar04h": {"native_bindings":{"elg_bpp":32, "elg_offset_x":232, "elg_offset_y":73, "elg_type":1}, "native_origin":[232, 73], "native_size":[316, 527], "raster_size":[2212, 3689], "texture_scale":[7.0, 7.0]},
	"nar04j": {"native_bindings":{"elg_bpp":32, "elg_offset_x":232, "elg_offset_y":73, "elg_type":1}, "native_origin":[232, 73], "native_size":[316, 527], "raster_size":[316, 527]},
	"nar04m": {"native_bindings":{"elg_bpp":32, "elg_offset_x":155, "elg_offset_y":50, "elg_type":1}, "native_origin":[155, 50], "native_size":[484, 550], "raster_size":[1936, 2200], "texture_scale":[4.0, 4.0]},
	"nar04n": {"native_bindings":{"elg_bpp":32, "elg_offset_x":155, "elg_offset_y":50, "elg_type":1}, "native_origin":[155, 50], "native_size":[484, 550], "raster_size":[1936, 2200], "texture_scale":[4.0, 4.0]},
	"nar06c": {"native_bindings":{"elg_bpp":32, "elg_offset_x":199, "elg_offset_y":66, "elg_type":1}, "native_origin":[199, 66], "native_size":[333, 534], "raster_size":[1998, 3204], "texture_scale":[6.0, 6.0]},
	"nar06d": {"native_bindings":{"elg_bpp":32, "elg_offset_x":199, "elg_offset_y":66, "elg_type":1}, "native_origin":[199, 66], "native_size":[333, 534], "raster_size":[1998, 3204], "texture_scale":[6.0, 6.0]},
	"nar06h": {"native_bindings":{"elg_bpp":32, "elg_offset_x":199, "elg_offset_y":66, "elg_type":1}, "native_origin":[199, 66], "native_size":[333, 534], "raster_size":[333, 534]},
	"nar06m": {"native_bindings":{"elg_bpp":32, "elg_offset_x":199, "elg_offset_y":66, "elg_type":1}, "native_origin":[199, 66], "native_size":[333, 534], "raster_size":[333, 534]},
	"sak01": {"base_size":[751, 1033], "composition":"replace_rgba_without_alpha_blend", "coordinate_space":"accepted_master_local", "native_bindings":{"elg_bpp":32, "elg_offset_x":170, "elg_offset_y":26, "elg_type":1}, "native_origin":[170, 26], "native_size":[417, 574], "patch_rect":[302, 180, 480, 364], "raster_size":[751, 1033], "texture_scale":[1.8009592326139088, 1.7996515679442509]},
}


static func retain(location: Dictionary, action: Dictionary, stage, catalog) -> bool:
	if location.get("source") != "OT" or not location.get("step") is String or not CALLS.has(location.step):
		return false
	var row: Array = CALLS[location.step]
	var base: String = row[0].get_slice("-", 0)
	if location.get("scene") != base + ".sob" or not _identity(location, action, base, row):
		return false
	if stage == null or stage._paused or catalog == null:
		return false
	var live = stage._ot_approx_host
	var scope := {"scene":location.scene, "source":"OT", "visit_id":location.visit_id}
	if live == null or not live.active() or live.scope != scope or stage._ot_visual_scope != scope:
		return false
	var expected: Dictionary = PAGES[row[0]]
	var layers: Dictionary = stage._sprite_data
	var incoming: bool = live.transition.is_active()
	if incoming:
		var pending: Dictionary = live.transition.active
		if pending.get("scope") != scope or pending.get("owner") != live.transition.port.clock.serial \
				or not pending.get("new_frame", {}).get("layers") is Dictionary:
			return false
		layers = pending.new_frame.layers
	elif live.model.publication_pending or live.model.visible_index != live.model.logical_to_physical[0] \
			or stage._sprite_nodes.size() != expected.size():
		return false
	if layers.size() != expected.size():
		return false
	if expected.is_empty():
		return not incoming and _empty_backdrop(stage, catalog)
	for slot: String in expected:
		var layer: Dictionary = layers.get(slot, {})
		var pin: Array = expected[slot]
		if not _matching_layer(location.scene, layer, pin):
			return false
		var asset: Dictionary = layer.asset
		var texture: Texture2D = catalog.texture(asset, {"pc_five_canvas_filter":true}) \
				if Mapped.view_word(asset) > 0 else catalog.texture(asset)
		if texture == null:
			return false
		if incoming:
			if not float(layer.get("opacity", 0)) > 0.0:
				return false
		else:
			var node: TextureRect = stage._sprite_nodes.get(slot)
			if not is_instance_valid(node) or not node.is_visible_in_tree() or not node.modulate.a > 0.0 \
					or node.texture == null or not node.get_global_rect().intersects(stage.get_global_rect()):
				return false
			# The catalogue may have reloaded the same verified raster.
			if node.texture != texture:
				var meta: StringName = Store.VERIFIED_RASTER_ID
				if not texture.has_meta(meta) or node.texture.get_meta(meta, "") != texture.get_meta(meta):
					return false
	return true


static func _matching_layer(scene: String, layer: Dictionary, pin: Array) -> bool:
	var key := "OT:CHR.LPK/%s.elg" % pin[0]
	var request := {"source":"OT", "scene":scene, "asset_key":key, "site":pin[1], "use_id":pin[2], "role":pin[3]}
	var box: Array = pin[4]
	var rect := [pin[5], pin[7] if pin.size() == 8 else box[1], box[2], box[3]]
	var asset: Dictionary = layer.get("asset", {})
	return asset.get(Pictures.MARKER) == true and asset.get("asset_key") == key \
			and Transition._same(asset.get("image_selection_request"), request) \
			and Transition._same(asset.get("geometry"), GEOMETRY[pin[0]]) \
			and Transition._same(layer.get("canvas"), [800,600]) and _saved_rect(layer.get("rect"), rect) \
			and Transition._same(layer.get("z"), pin[6]) and Rect2(rect[0],rect[1],rect[2],rect[3]).intersects(Rect2(0,0,800,600))


# The viewport-to-save conversion uses 32-bit Vector2. Preserve only the
# subpixel roundoff from that conversion, never an actual layout change.
static func _saved_rect(actual: Variant, expected: Array) -> bool:
	if not actual is Array or actual.size() != 4:
		return false
	for i: int in 4:
		var value: Variant = actual[i]
		if not (value is int or value is float) or not is_finite(value) or absf(value - expected[i]) > 0.001:
			return false
	return true


static func _empty_backdrop(stage, catalog) -> bool:
	var key := "OT:PIC.LPK/bg65.elg"
	var request := {"source":"OT", "scene":"s04_06l.sob", "asset_key":key, "site":2840, "use_id":50872, "role":"background"}
	var asset: Dictionary = stage._background_data.get("asset", {})
	return asset.get(Pictures.MARKER) == true and asset.get("asset_key") == key \
			and Transition._same(asset.get("image_selection_request"), request) \
			and stage._background.is_visible_in_tree() and stage._background.modulate.a > 0.0 \
			and stage._background.texture != null and catalog.texture(asset) == stage._background.texture


static func _identity(location: Dictionary, action: Dictionary, base: String, row: Array) -> bool:
	var site: String = location.step.get_slice(":", 2)
	if not location.get("epoch") is String or location.epoch.is_empty() or not location.get("visit_id") is String \
			or location.visit_id.is_empty() or action.get("epoch") != location.epoch or action.get("visit_id") != location.visit_id \
			or action.get("id") != location.step or action.get("kind") != "action" or action.get("wait") != "none" \
			or action.get("priority") != "production_fallback" or action.get("fallback_domain") != "sprite" \
			or action.has("actions") or action.get("native_dispatched", false) or action.has("ot_recall_visit") \
			or action.has("when") or action.get("origin") != {"locator":"story/scene_ot_%s.tjs" % base,
				"system":"legacy_production", "site":site}:
		return false
	if row[1] == "remove":
		return action.get("command") == "stage.sprite_remove" and not action.has("media") \
				and Transition._same(action.get("args"), {"all":row[2] == -1,"direction":null,"duration_ms":0,"slot":row[2]})
	if row[1] == "move":
		return action.get("command") == "stage.sprite_move" and not action.has("media") \
				and Transition._same(action.get("args"), {"canvas":[1920,1080],"duration_ms":300,"position":row[3],"slot":row[2]})
	if row[1] == "z":
		return action.get("command") == "stage.sprite_z" and not action.has("media") \
				and Transition._same(action.get("args"), {"slot":row[2],"z":row[3]})
	var expected := {"canvas":[1920,1080], "family":row[7], "operation":row[3], "rect":row[5], "slot":row[2], "z":row[6]}
	return action.get("command") == "stage.sprite_show" and Transition._same(action.get("args"), expected) \
			and action.get("media") == {"product_asset":"legacy_game:story_assets/chr__%s.png" % row[4]}
