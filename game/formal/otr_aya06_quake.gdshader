shader_type canvas_item;
render_mode unshaded;

uniform sampler2D page : filter_linear, repeat_disable;
uniform vec2 displacement = vec2(0.0);

void fragment() {
	vec2 point = UV - displacement / vec2(800.0,600.0);
	if (any(lessThan(point,vec2(0.0))) || any(greaterThanEqual(point,vec2(1.0)))) {
		COLOR = vec4(0.0,0.0,0.0,1.0);
	} else {
		COLOR = texture(page, point);
	}
}
