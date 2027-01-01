shader_type canvas_item;
render_mode unshaded;
uniform sampler2D scene : hint_screen_texture, filter_linear_mipmap, repeat_disable;
uniform bool chapter = false;

// A modal owns its controls in the safe area. Extend only the
// full-height dimmer so children and keyboard focus never move.
void vertex() {
	VERTEX.x += (UV.x * 2.0 - 1.0) * (240.0 / 1.125);
}
void fragment() {
	vec4 wash = chapter ? mix(vec4(.08235,.16863,.28627,.25098),vec4(.07843,.14902,.24314,.58039),UV.y)
	                    : vec4(.0549,.14118,.23922,.502);
	vec3 frame = textureLod(scene, SCREEN_UV, chapter ? 1.4 : 2.4).rgb;
	COLOR = vec4(mix(frame,wash.rgb,wash.a),1.);
}
