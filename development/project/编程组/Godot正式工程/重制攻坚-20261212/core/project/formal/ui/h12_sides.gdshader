shader_type canvas_item;
render_mode unshaded;
uniform sampler2D frame : hint_screen_texture, filter_linear_mipmap, repeat_disable;
uniform vec2 inner;
void fragment(){
	vec2 uv = (SCREEN_UV - .5) * min(inner.x,inner.y) + .5;
	uv = clamp(uv, .5-.44*inner, .5+.44*inner);
	vec3 c = textureLod(frame,uv,5.).rgb;
	float l=dot(c,vec3(.299,.587,.114));
	COLOR=vec4(.42*mix(vec3(l),c,.55),1.);
}
