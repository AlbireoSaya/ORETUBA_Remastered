shader_type canvas_item;
render_mode unshaded;
uniform vec4 stock : source_color = vec4(.027,.063,.133,.59);
void fragment(){
	float a = stock.a;
	float t = UV.y;
	float ramp = t<.21 ? mix(0.,a*.8,t/.21) :
		(t<.46 ? mix(a*.8,a,(t-.21)/.25) :
		(t<.73 ? mix(a,a-.015,(t-.46)/.27) : mix(a-.015,a+.11,(t-.73)/.27)));
	COLOR *= vec4(stock.rgb,clamp(ramp,0.,1.));
}
