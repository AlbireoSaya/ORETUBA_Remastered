shader_type canvas_item;
render_mode unshaded, blend_disabled;
// Bounded scalar candidate: verified OT3148 midpoint solid fixtures and
// endpoint behavior; unbundled OT3118 arbitrary pixel receipt still pending.
uniform sampler2D old_page : filter_nearest, repeat_disable;
uniform sampler2D new_page : filter_nearest, repeat_disable;
uniform ivec2 native_size = ivec2(800,600);
uniform int progress = 0;
void fragment() {
	ivec2 q=clamp(ivec2(floor(UV*vec2(native_size))),ivec2(0),native_size-ivec2(1));
	ivec3 a=ivec3(floor(texelFetch(old_page,q,0).rgb*255.0+0.5));
	ivec3 b=ivec3(floor(texelFetch(new_page,q,0).rgb*255.0+0.5));
	ivec3 result=progress<=0 ? a : (progress>=255 ? b : clamp(a+ivec3(floor(vec3((b-a)*progress)/256.0)),ivec3(0),ivec3(255)));
	COLOR=vec4(vec3(result)/255.0,1.0);
}
