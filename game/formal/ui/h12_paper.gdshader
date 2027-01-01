shader_type canvas_item;
render_mode unshaded;
// The two washes follow r38's independent crop, opacity and directional masks.
uniform sampler2D city : source_color, filter_linear, repeat_disable;
uniform sampler2D paper : source_color, filter_linear, repeat_disable;
uniform vec2 extent = vec2(1280.,960.);
uniform vec4 stock : source_color = vec4(.98,.99,1.,1.);
uniform int variant = 0;
uniform float border = 0.;
uniform float band = 0.;
uniform float ruled = 0.;
uniform bool rules = false;
uniform bool full_width_rules = false;
float sat(float a){return clamp(a,0.,1.);}
void fragment() {
	// Keep the ruled lines registered to the reading area. Extend the
	// decorative washes to the edges at their original aspect.
	float width = extent.x * 1.125;
	float wing = max(0., (width - 1440.) * .5);
	vec2 p = UV * vec2(width,1080.);
	vec3 c = texture(paper,vec2(UV.x, (UV.y-.5)*1440./max(width,1440.)+.5)).rgb;
	vec4 tint = mix(vec4(.847,.937,1.,.36),vec4(1.,1.,1.,.66),sat(dot(UV,vec2(.78,.22))/.45));
	c = mix(c,tint.rgb,tint.a);
	if (variant==0) {
		vec2 ci = vec2(textureSize(city,0));
		vec2 left = p-vec2(-92.,636.);
		vec2 right = p-vec2(750.+wing*2.,-4.);
		float h = 1380.*ci.y/ci.x;
		vec3 skyline = texture(city,(left+vec2(0.,(h-510.)*.63))/vec2(1380.,h)).rgb;
		float alpha = sat(1.-left.x/648.6)*sat((left.y-35.7)/474.3)*.433;
		c *= mix(vec3(1.),skyline,alpha);
		h = 1260.*ci.y/ci.x;
		vec3 castle = texture(city,(right+vec2(540.,(h-208.)*.42))/vec2(1260.,h)).rgb;
		alpha = sat((right.x+.176*right.y)/756.)*sat((208.-right.y)/191.36)*.37;
		c *= mix(vec3(1.),castle,alpha);
		float margin = 55. + (full_width_rules ? 0. : wing);
		if (rules && p.x>=margin && p.x<=width-margin && (abs(p.y-112.)<.61 || abs(p.y-981.)<.61)){
			c=mix(c,vec3(.25,.55,.73),p.y<160. ? .7-.46*UV.x : .38);
		}
	} else {
		c = mix(c,stock.rgb,.45);
	}
	COLOR *= vec4(c,stock.a);
}
