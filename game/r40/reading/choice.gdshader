shader_type canvas_item;
render_mode unshaded;
uniform sampler2D twin : source_color, filter_linear, repeat_disable;
uniform sampler2D paper : source_color, filter_linear, repeat_disable;
uniform vec2 extent = vec2(437.,68.);
uniform bool hot = false;
uniform bool recommended = false;
uniform bool blocked = false;
float sat(float x){ return clamp(x,0.,1.); }
void fragment(){
	vec2 pt=UV*extent;
	float radius=extent.y*.5;
	vec2 d=vec2(max(0.,abs(pt.x-extent.x*.5)-(extent.x*.5-radius)),pt.y-radius);
	float inner=radius-length(d);
	float t=UV.x+.04*(UV.y-.5);
	vec3 edge=recommended?vec3(.766,.914,1.):vec3(.912,.969,1.);
	vec3 c=mix(edge,vec3(.988,.996,1.),sat(min(t,1.-t)*3.67));
	if(recommended){c=mix(c,vec3(.878,.952,1.),smoothstep(.3,.76,t)*.65);}
	float h=1.08*extent.x*float(textureSize(twin,0).y)/float(textureSize(twin,0).x);
	vec3 wash=texture(twin,(pt+vec2(0.,(h-extent.y)*.54))/vec2(1.08*extent.x,h)).rgb;
	float alpha=.35*sat((.23-min(UV.x,1.-UV.x))/.18);
	c *= mix(vec3(1.),wash,alpha)*mix(vec3(1.),texture(paper,UV).rgb,.07);
	vec3 rim = recommended ? vec3(.33,.60,.76) : vec3(.67,.81,.89);
	if(hot) {
		c=mix(vec3(.071,.34,.53),vec3(.078,.498,.706),1.-abs(2.*t-1.));
		c=1.-(1.-c)*(1.-alpha*wash);
		rim=vec3(.77,.91,.98);
	}
	if(blocked){c=vec3(.84,.89,.92);}
	c=mix(c,rim,1.-smoothstep(.1,1.,abs(inner-4.45)));
	c=mix(vec3(1.),c,smoothstep(0.,hot?2.:1.,inner));
	COLOR*=vec4(c,smoothstep(-.4,.55,inner));
}
