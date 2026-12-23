shader_type canvas_item;
render_mode unshaded;
uniform sampler2D scene : hint_screen_texture, filter_linear_mipmap, repeat_disable;
uniform bool chapter = false;

void fragment() {
	vec4 wash = chapter ? mix(vec4(.08235,.16863,.28627,.25098),vec4(.07843,.14902,.24314,.58039),UV.y)
	                    : vec4(.0549,.14118,.23922,.502);
	vec3 frame = textureLod(scene, SCREEN_UV, chapter ? 1.4 : 2.4).rgb;
	COLOR = vec4(mix(frame,wash.rgb,wash.a),1.);
}
