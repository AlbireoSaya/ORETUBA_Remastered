extends RefCounted

# ASU21 only. Cross-sections are measured in the 1934 x 1450 source.
# Each triple gives the station along a blade and both painted edges.
# Blades 2, 4 and 10 run vertically, so these three swap X and Y.
const STATIONS := [
	[67,742,742, 70,743,747, 75,745,758, 80,748,766, 85,751,772, 90,754,775,
	95,757,777, 105,764,779, 115,769,779, 125,773,779, 132,775,778, 137,776,776],
	[139,970,970, 145,965,971, 150,961,971, 155,958,972, 160,957,972,
	165,957,971, 175,959,969, 185,961,967, 194,964,965],
	[66,1635,1635, 72,1631,1635, 90,1626,1635, 100,1621,1636, 110,1618,1634,
	120,1616,1630, 130,1613,1624, 140,1610,1617, 145,1609,1613, 150,1609,1609],
	[1346,290,290, 1355,284,287, 1365,276,283, 1375,266,278, 1385,256,272,
	1390,253,268, 1395,250,262, 1400,246,250, 1403,245,245],
	[212,1489,1489, 215,1484,1488, 220,1473,1486, 225,1470,1485, 230,1467,1483,
	240,1465,1479, 245,1465,1476, 255,1466,1472, 265,1466,1469, 272,1466,1466],
	[597,930,930, 605,921,929, 610,916,929, 620,911,928, 630,907,927,
	640,905,927, 655,904,924, 660,905,922, 670,905,915, 680,904,909, 688,902,903],
	[730,1171,1171, 740,1167,1173, 755,1164,1177, 770,1160,1181, 780,1157,1184,
	785,1157,1185, 795,1159,1187, 805,1162,1188, 815,1166,1187, 820,1168,1185,
	825,1168,1183, 835,1167,1175, 842,1166,1170, 845,1166,1166],
	[229,1268,1268, 235,1265,1270, 240,1263,1273, 250,1262,1278, 260,1262,1281,
	270,1264,1285, 280,1268,1290, 290,1273,1296, 300,1283,1304, 305,1290,1307,
	310,1298,1310, 315,1305,1313, 322,1317,1317],
	[59,1337,1337, 65,1340,1342, 75,1344,1354, 85,1347,1364, 95,1350,1371,
	105,1353,1376, 115,1356,1379, 130,1359,1380, 140,1360,1381, 155,1362,1378,
	165,1364,1376, 175,1365,1373, 185,1368,1371, 190,1370,1370],
	[1763,716,716, 1770,712,714, 1780,704,710, 1790,696,705, 1800,684,699,
	1810,673,693, 1815,670,691, 1825,666,686, 1835,664,682, 1845,664,677,
	1855,662,672, 1860,663,669, 1867,662,664],
	[956,1885,1885, 962,1883,1887, 970,1882,1892, 980,1881,1897, 989,1879,1898,
	997,1877,1897, 1006,1876,1894, 1014,1875,1891, 1022,1875,1887,
	1030,1875,1884, 1038,1876,1881, 1047,1876,1876],
]
const SCALE := Vector2(1934.0/800.0,1450.0/600.0)
const PAD := 5

# The original is never modified: image is a private CPU copy returned
# by Texture2D.get_image(). Only small patches are traversed in script.
func lift(image: Image) -> Array[Dictionary]:
	assert(image.get_size()==Vector2i(1934,1450))
	var leaves: Array[Dictionary] = []
	for i in range(STATIONS.size()):
		leaves.append(_lift_one(image,i))
	return leaves

func _lift_one(image: Image, i: int) -> Dictionary:
	var s: Array = STATIONS[i]
	var swap := i==2 or i==4 or i==10
	var sky := i==3 or i==4
	var border := 13 if sky else PAD
	var left: int = s[0]-border
	var right: int = s[-3]+border
	var top := 1450 if not swap else 1934
	var bottom := 0
	var span := PackedVector2Array()
	var k := 0
	for u in range(left,right+1):
		while k+6 < s.size() and u>s[k+3]:
			k+=3
		var w := clampf(inverse_lerp(s[k],s[k+3],u),0.0,1.0)
		var bounds := Vector2(lerpf(s[k+1],s[k+4],w),lerpf(s[k+2],s[k+5],w))
		span.append(bounds)
		top = mini(top,floori(bounds.x)-border)
		bottom = maxi(bottom,ceili(bounds.y)+border)

	var lo := Vector2i(top,left) if swap else Vector2i(left,top)
	var hi := Vector2i(bottom,right) if swap else Vector2i(right,bottom)
	var extent := hi-lo+Vector2i.ONE
	var clean := image.get_region(Rect2i(lo,extent))
	var blade := Image.create(extent.x,extent.y,false,Image.FORMAT_RGBA8)
	var mid := (Vector2(lo)+Vector2(hi)+Vector2.ONE)*0.5
	var along := Vector2(s[-3]-s[0],0.5*(s[-2]+s[-1]-s[1]-s[2])).normalized()
	if swap:
		along = Vector2(-along.y,-along.x)
	var radius := Vector2.ZERO
	for u in range(left,right+1):
		var bounds := span[u-left]
		for v in range(floori(bounds.x)-border,ceili(bounds.y)+border+1):
			var d := minf(minf(v-bounds.x,bounds.y-v),minf(u-s[0],s[-3]-u))
			var pos := Vector2i(v,u) if swap else Vector2i(u,v)
			var source := image.get_pixelv(pos)
			# Premultiply before filtering to avoid light and dark background halos.
			if d > -1.5:
				var alpha := smoothstep(-1.45,1.05,d)
				if i!=10:
					var key := minf(source.g-source.r,source.g-source.b)
					alpha *= smoothstep(0.006,0.135,key)
				var ink := Color(0.32,0.70,0.40).lerp(source,smoothstep(0.02,0.92,alpha))
				blade.set_pixelv(pos-lo,Color(ink.r*alpha,ink.g*alpha,ink.b*alpha,alpha))
				var a := Vector2(pos)+Vector2(0.5,0.5)-mid
				radius.x = maxf(radius.x,absf(along.dot(a)))
				radius.y = maxf(radius.y,absf(along.cross(a)))
			# The two small sky leaves cast a pale bloom past their tips.
			# Match both sides of this gradient before the moving lock reads it.
			if sky and (i==3 or pos.y<246):
				var fill := _blue_sky(image,pos)
				var cover := smoothstep(-13.0,-6.0,d)*smoothstep(205,211,pos.y)
				clean.set_pixelv(pos-lo,source.lerp(fill,cover))
				continue
			if d <= -PAD:
				continue
			var point := Vector2(u,v)
			var direction := _tangent(i,point)
			var a := _anchor(point,direction,span,left)
			var b := _anchor(point,-direction,span,left)
			var mix := point.distance_to(a) / a.distance_to(b)
			if swap:
				a = Vector2(a.y,a.x)
				b = Vector2(b.y,b.x)
			var fill := _sample(image,a).lerp(_sample(image,b),mix)
			if i==8:
				# Borrow the neighbouring tree crown along the same slope.
				# A directional smear would stretch the tiny individual twigs.
				var edge := 159.6+0.476*(v-1363)+0.00475*(v-1363)*(v-1363)
				var donor := image.get_pixel(u+100,v-40)
				# Match only canopy detail. The source has a different cloud
				# contour here, so its bright sky must not replace this one.
				var foliage := smoothstep(93.0,119.0,u)*(1.0-smoothstep(edge-8.0,edge,u))
				foliage *= (1.0-smoothstep(0.45,0.638,donor.r))*smoothstep(-4.0,5.0,d)
				fill = fill.lerp(donor,foliage*0.83)
			if i==4 and pos.y<254:
				fill = _blue_sky(image,pos).lerp(fill,smoothstep(246,254,pos.y))
			clean.set_pixelv(pos-lo,source.lerp(fill,smoothstep(-5.0,-1.6,d)))
	image.blit_rect(clean,Rect2i(Vector2i.ZERO,extent),lo)
	return {"image":blade,"centre":mid/SCALE,"along":along,"radius":radius/SCALE+Vector2(2.4,3.4)}

func _blue_sky(image: Image, p: Vector2i) -> Color:
	if p.x < 1430:
		return image.get_pixel(1341,p.y).lerp(image.get_pixel(1419,p.y),(p.x-1341)/78.0)
	var a := image.get_pixel(1446,p.y)
	var b := image.get_pixel(1498,clampi(p.y,218,244))
	return a.lerp(b,clampf((p.x-1446)/52.0,0.0,1.0))

# Continue the paint in the local direction of the concealed linework.
# Hair on the right needs two tangents: a high lock and a lower, flatter one.
func _tangent(i: int, p: Vector2) -> Vector2:
	match i:
		5: return Vector2(lerpf(-0.158,-0.075,smoothstep(653,686,p.x)),1)
		6: return Vector2(lerpf(0.03,0.319,smoothstep(760,782,p.x)),1)
		7: return Vector2(lerpf(0.113,0.015,smoothstep(272,310,p.x)),1)
		8: return Vector2(0.45+0.009*(p.y-1360.0),1)
		9:
			var slope := 0.54+0.0025*(p.x-1814.0)
			if p.y>688.0 and p.x<1803.0:
				slope = 0.343+0.0015*(p.x-1788.0)
			return Vector2(1,slope)
	return Vector2.DOWN

func _anchor(p: Vector2, step: Vector2, span: PackedVector2Array, left: int) -> Vector2:
	var q := p+step
	var station := roundi(q.x)-left
	while station>=0 and station<span.size():
		var pair := span[station]
		if q.y<pair.x-PAD or q.y>pair.y+PAD:
			break
		q += step
		station = roundi(q.x)-left
	return q

func _sample(image: Image, p: Vector2) -> Color:
	var x := floori(p.x)
	var y := floori(p.y)
	var row1 := image.get_pixel(x,y).lerp(image.get_pixel(x+1,y),p.x-x)
	var row2 := image.get_pixel(x,y+1).lerp(image.get_pixel(x+1,y+1),p.x-x)
	return row1.lerp(row2,p.y-y)
