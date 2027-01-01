shader_type canvas_item;
render_mode unshaded;

// An unobtrusive frame for protected 4:3 compositions. Interpolate broad
// colour bands without repeating people, type or architecture. Read only
// the current texture. No backbuffer, mip rebuild or extra camera.
void fragment() {
	float edge = abs(UV.x-0.5) * 8.0 - 3.0;
	if (edge < 0.0) { discard; }
	float side = step(0.5, UV.x);
	vec3 top = vec3(0.0);
	vec3 mid = vec3(0.0);
	vec3 low = vec3(0.0);
	for (int i = 0; i < 4; i++) {
		float u = 0.024 + 0.036 * float(i);
		float x = mix(u, 1.0-u, side);
		float y = (float(i)-1.5)*0.026;
		top += texture(TEXTURE, vec2(x, 0.16+y)).rgb;
		mid += texture(TEXTURE, vec2(x, 0.50+y)).rgb;
		low += texture(TEXTURE, vec2(x, 0.84+y)).rgb;
	}
	vec3 tint = mix(mix(top, mid, UV.y), mix(mid, low, UV.y), UV.y) * 0.25;
	float luminance = dot(tint, vec3(0.2126, 0.7152, 0.0722));
	tint = mix(tint, vec3(luminance), 0.30);
	float shade = 0.52 - 0.23*edge - 0.11*exp(-edge*27.0);
	COLOR = vec4(tint * shade, COLOR.a);
}
