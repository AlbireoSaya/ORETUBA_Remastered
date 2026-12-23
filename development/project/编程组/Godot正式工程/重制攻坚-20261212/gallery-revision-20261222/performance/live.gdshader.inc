uniform float performance_beat;
uniform bool concert_mono = false;
void fragment() {
	vec2 dims = vec2(800.,600.);
	vec2 p = UV*dims;
	float friends = smoothstep(328.,473.,p.x+(.51*p.y-121.));
	float bounce = mix(perform_a.z,perform_a.w,friends);
	float corner = smoothstep(534.,634.,p.x)*(1.-smoothstep(184.,280.,p.y));
	float nearer = smoothstep(512.,575.,p.y)*(1.-smoothstep(366.,464.,p.x));
	// Each side follows a different takeoff time. Dampen only at cropped edges.
	vec2 crowd = vec2(mix(-2.63,2.08,friends)*perform_b.z+2.64*bounce,-13.52*bounce);
	crowd += vec2(-1.83,6.25)*(corner+nearer)*perform_a.x;
	crowd *= smoothstep(vec2(0.),vec2(53.,52.),min(p,dims-p));
	// On the front layer, the face and hair root have a single rigid offset.
	float hand = smoothstep(490.,700.,p.x)*(1.-smoothstep(325.,424.,p.y));
	hand = max(hand,1.-smoothstep(205.,325.,p.x));
	float face = 1.-smoothstep(131.,179.,length(p-vec2(436.,239.)));
	hand *= 1.-face;
	float core = (1.-smoothstep(319.,506.,p.y));
	float jump = mix(perform_a.x,perform_a.y,max(core,face));
	float accent = perform_b.x;
	vec2 actor = vec2(3.08*perform_b.y+3.96*jump,-14.95*jump);
	actor += hand*vec2(3.56*accent+1.64*perform_b.z,-6.69*accent);
	actor *= smoothstep(vec2(0.),vec2(40.,39.),min(p,dims-p));
	vec2 foreground = (p-actor)/dims;
	float follow = textureLod(perf_map,foreground,0.).b;
	vec2 src = (p-mix(crowd,actor,follow))/dims;
	vec4 texel = textureLod(TEXTURE,src,0.);
	vec2 art = cg_sheet.xy+src*cg_sheet.zw;
	if (all(lessThan(abs(art-vec2(433.,237.)),vec2(122.,114.)))) {
		for(int i=0; i<cg_eye_count; i++) {
			float shut = cg_gesture[int(texelFetch(cg_lookup,ivec2(i,6),0).w)].w;
			if(shut>.0001) {
				texel.rgb = finish_eye(TEXTURE,texel.rgb,art,i,shut);
			}
		}
	}
	// Broad coloured glows move in opposing sweeps. Keep a low amplitude on
	// faces, with a warm crest from the left and a cool edge on the raised arm.
	float amber = (p.x-.31*p.y)-210.-317.*perform_b.y;
	float cyan = (p.x+.49*p.y)-709.-268.*perform_b.z;
	float peak = pow(.5+.5*perform_b.w,3.);
	float left_beam = exp(-amber*amber/15872.)*(1.-smoothstep(133.,632.,p.y));
	float right_beam = exp(-cyan*cyan/12672.)*(1.-smoothstep(126.,617.,p.y));
	vec3 rays = vec3(1.,.59,.175)*left_beam+vec3(.35,.52,1.)*right_beam;
	rays += vec3(.70,.33,.45)*peak*(1.-smoothstep(0.,510.,p.y));
	float spotlight = (concert_mono ? .039 : .175)*(1.-face*.69);
	texel.rgb += (1.-texel.rgb)*spotlight*rays;
	if (concert_mono) {
		texel.rgb = vec3(dot(texel.rgb,vec3(.299,.587,.114)));
	}
	COLOR = texel;
}
