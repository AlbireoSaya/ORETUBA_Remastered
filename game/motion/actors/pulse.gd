extends RefCounted
## The established neutral respiratory and blink track with fixed story weights.
## Seconds belong to this actor only. Voice is applied by the story player.
const LIDS := [0.80,5.39,9.58,14.37,18.11,22.82,26.10,31.75,35.07]
const WIND := 0.38
var clock := 0.0


func _bump(x: float, start: float, top: float, hold: float, end: float) -> float:
	return smoothstep(start,top,x)*(1.0-smoothstep(hold,end,x))


func _blink(t: float) -> float:
	var phase := fposmod(t,39.4)
	for at: float in LIDS:
		var age := phase-at
		if age <= 0.0 or age >= 0.42:
			continue
		if age <= 0.182:
			return smoothstep(0.0,0.126,age)
		var u := (age-0.182)/(0.420-0.182)
		return (1.0-smoothstep(0.0,1.0,u))*(1.0-0.40*u*u)
	return 0.0


func _lift(t: float) -> float:
	var time := t/4.63+0.129+0.034*sin(t*0.515+0.40)+0.018*sin(t*0.839+0.60)
	var depth := 0.84+0.108*sin(0.472*t+0.47)+0.058*sin(0.837*t+0.94)
	var lift := _bump(fposmod(time,1.0),0.0,0.362,0.399,0.906)
	return clampf((1.88*lift-0.88)*depth,-1,1)


func sample(t: float, dt: float) -> Dictionary:
	var opener := 1.0-smoothstep(0.20,1.06,t)
	var glance := _bump(fposmod(t,11.70),3.47,3.85,4.22,4.79)
	var gaze := Vector2(0.158*sin(t*1.31)+0.123*sin(t*0.426)-0.49*opener,
			-0.113*cos(t*0.78)+0.18*opener) + Vector2(-0.35,-0.15)*glance
	gaze.x *= -1.0
	var wind := 0.340+0.143*sin(1.046*t+0.31)+0.096*sin(1.94*t-0.74)
	wind += 0.054*sin(3.07*t+1.76)
	var gust := maxf(_bump(fposmod(t,16.69),1.98,2.96,3.31,5.60),
		_bump(fposmod(t,27.85),10.65,11.76,12.32,14.4))
	wind -= 0.33*_bump(fposmod(t,18.06),7.30,8.21,8.46,9.52)
	wind = lerpf(wind,0.95+0.04*sin(5.6*t),gust)
	var neck := _lift(t-0.16)
	var sway := 0.348*sin(t*0.742-0.60)+0.113*sin(t*0.337+0.21)
	var brace := 0.76*smoothstep(0.09,0.97,gust)*WIND
	var head := Vector2(0.23*sin(0.858*t-0.67)+0.17*sin(0.43*t+0.89)-0.41*opener,0)
	head.x += 0.064*gaze.x
	head.x = -head.x-0.18*brace
	head.y = 0.099*sin(0.73*t-0.31)+0.062*sin(0.442*t+0.83)+0.080*glance+0.105*brace-0.093*neck
	return {"t":t,"dt":dt,"blink":_blink(t),"gaze":gaze.clamp(-Vector2.ONE,Vector2.ONE),
		"head":head.clamp(-Vector2.ONE,Vector2.ONE),"wind":clampf(wind*WIND,-1.0,1.0),
		"hair":1.0,"scarf":1.0,"breath":_lift(t),"neck_breath":neck,"hand_breath":_lift(t-0.24),
		"lean":clampf(sway-0.238*_lift(t-0.37),-1.0,1.0),"reaction":brace}
