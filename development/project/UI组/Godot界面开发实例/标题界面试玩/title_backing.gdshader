shader_type canvas_item;
render_mode unshaded;

uniform float interaction = 0.0;

void fragment() {
	float center = sin(PI * UV.x);
	float light = 1.0 - UV.y;
	vec3 lake_blue = vec3(12.0 + 6.0 * UV.y, 43.0 + 13.0 * light, 76.0 + 20.0 * light) / 255.0;
	float opacity = 0.40 + 0.19 * center;

	if (interaction == 1.0) {
		lake_blue += vec3(19.0, 34.0, 43.0) / 255.0;
		opacity += 0.07;
	} else if (interaction == 2.0) {
		lake_blue -= vec3(3.0, 10.0, 12.0) / 255.0;
		opacity += 0.17;
	}

	COLOR = vec4(lake_blue, opacity);
}
