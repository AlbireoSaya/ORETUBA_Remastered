shader_type canvas_item;
render_mode unshaded;
uniform vec2 extent = vec2(1280.,960.);
uniform float border = 13.0;
uniform float band = 19.0;
uniform float ruled = 44.0;
uniform vec4 red : source_color = vec4(.729, .333, .365, 1.);
uniform vec4 blue : source_color = vec4(.318, .502, .627, 1.);
uniform vec4 stock : source_color = vec4(1., .984, .949, 1.);
uniform vec4 ivory : source_color = vec4(1.,.992,.953,1.);
uniform vec4 ruling : source_color = vec4(.396,.58,.69,.07843);
uniform sampler2D city : source_color, filter_linear;
uniform int variant = 0;
uniform bool rules = true;
void fragment(){
	vec2 pt = UV * extent;
	vec2 d = min(pt, extent - pt);
	float edge = min(d.x,d.y);
	vec3 c = stock.rgb;
	if(variant == 0){
		c=mix(vec3(1.,.992,.965),vec3(.988,.965,.910),dot(UV,vec2(.55,.45)));
		c=mix(c,vec3(.796,.902,.918),.79*(1.-smoothstep(0.,.73,length(UV-vec2(.94,1.04)))));
		vec2 st=(UV-vec2(.48,.52))/vec2(.52,.48);
		vec3 skyline=texture(city,clamp(st,0.,1.)*vec2(1.,.91)+vec2(0.,.055)).rgb;
		skyline=mix(vec3(dot(skyline,vec3(.299,.587,.114))),skyline,.35);
		c*=mix(vec3(1.),skyline,.16*(1.-smoothstep(.02,1.,length(1.-st))));
	}
	if(variant==1){
		c=mix(c,vec3(.773,.898,.918),1.-smoothstep(0.,.84,length((UV-vec2(1.04,.97))/vec2(.58,.61))));
	}
	float inset = variant==1 ? 34. : (variant==0 ? 19. : border);
	if(variant==2 && ruled==45.){
		float t = dot(pt,vec2(1.))/(extent.x+extent.y);
		c = mix(vec3(.996,.996,.969),vec3(.984,.957,.898),min(1.,t/.8));
		c = mix(c,vec3(.871,.925,.929),max(0.,(t-.8)*5.));
	}
	if (d.x>(variant==0 ? 25. : inset) && pt.y>inset+ruled-1.5 && d.y>inset && ruled>0.){
		float line=abs(mod(pt.y-inset+.5,ruled)-.5);
		c=mix(c,ruling.rgb,(1.-smoothstep(.15,.85,line))*ruling.a);
	}
	if (rules && d.x>49. && (abs(pt.y-128.5)<.60 || abs(pt.y-855.5)<.60)){
		c=mix(c,vec3(.4,.53,.64),.50);
	}
	// CSS -45deg runs from the lower right towards the upper left.
	float q = mod(dot(extent-pt,vec2(.70710678))/band,4.);
	vec3 stripe=mix(ivory.rgb,red.rgb,smoothstep(0.,.04,q)*(1.-smoothstep(.96,1.,q)));
	stripe=mix(stripe,blue.rgb,smoothstep(2.,2.04,q)*(1.-smoothstep(2.96,3.,q)));
	COLOR=vec4(mix(stripe,c,smoothstep(border-.55,border+.55,edge)),stock.a)*COLOR;
}

