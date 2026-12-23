shader_type canvas_item;
render_mode unshaded;
// finish.css .results:before. A mip level near 8 logical pixels plus separable
// Gaussian weights keeps the 13px blur confined to the photo behind the sheet.
void fragment() {
	vec2 uv = (UV-.5)*vec2(1280./1328.,960./1008.)+.5;
	vec2 stride = vec2(16./1328.,16./1008.);
	float lod=max(0.,log2(8./(1328.*TEXTURE_PIXEL_SIZE.x)));
	vec3 c=vec3(0.);
	for (int j=-2;j<=2;j++) {
		for (int i=-2;i<=2;i++) {
			vec2 offset=vec2(float(i),float(j));
			c+=textureLod(TEXTURE,uv+offset*stride,lod).rgb*exp(-dot(offset,offset)*.7574);
		}
	}
	c/=4.1368;
	c=mix(vec3(dot(c,vec3(.213,.715,.072))),c,.82);
	COLOR=vec4(mix(c,mix(vec3(.063,.141,.235),vec3(.086,.176,.259),UV.y),mix(.333,.502,UV.y)),1.);
}
