// Five role weights on the existing lattice. Sheet UV and the ocular chart
// stay in source space, including the OTA offset. Shared vertices preserve
// all contacts between the radio, hands and the intersecting pairs of legs.
void vertex() {
	vec2 scene = cg_sheet.xy + UV*cg_sheet.zw + vec2(4.,.5);
	vec2 index_uv = (scene*.2+.5)/vec2(162.,244.);
	vec4 weights = textureLod(perf_map,index_uv,0.);
	float right_front = textureLod(perf_map,index_uv+vec2(0.,.5),0.).r;
	vec2 offset = perform_a.xy*weights.r+perform_a.zw*weights.g;
	offset += perform_b.xy*weights.b+perform_b.zw*weights.a+perform_c.xy*right_front;
	vec2 border = min(UV,1.-UV)*cg_sheet.zw;
	offset *= clamp(border/vec2(8.,15.),vec2(0.),vec2(1.));
	VERTEX += offset/cg_sheet.zw;
}
void fragment() {
	vec4 ink = textureLod(TEXTURE,UV,0.);
	vec2 landmark = cg_sheet.xy+UV*cg_sheet.zw;
	if (iris_crop.z>0. && iris_crop.w>0. && all(lessThan(abs(landmark-vec2(312.,181.)),vec2(61.,41.)))) {
		for (int i=0; i<cg_eye_count; i++) {
			float shut = cg_gesture[int(texelFetch(cg_lookup,ivec2(i,6),0).w)].w;
			if (shut>.0001) {
				ink.rgb = iris_local(TEXTURE,ink.rgb,landmark,i,shut);
			}
		}
	}
	COLOR = ink;
}
