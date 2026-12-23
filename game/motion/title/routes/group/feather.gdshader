shader_type canvas_item;
render_mode unshaded;

uniform vec2 bend;
uniform float twist;
uniform float soft_light;
uniform bool free_flight;
uniform bool wire;
varying vec2 span;
varying vec2 source_uv;

void vertex() {
    span = UV;
    source_uv = VERTEX / vec2(800.0, 600.0);
    vec2 q = 2.0 * UV - 1.0;
    if (!free_flight) {
        // Each source feather and its soft halo travel on the same sheet.
        // Both rails at either side and the endpoints stay sewn to the page.
        float spine = 1.0 - smoothstep(0.44, 0.985, abs(q.x));
        float margin = 1.0 - smoothstep(0.36, 0.99, abs(q.y));
        float weight = spine * margin;
        VERTEX += (bend * (0.91 + 0.23 * q.x) + vec2(-q.y, q.x) * twist) * weight;
    } else {
        VERTEX.y += q.x * q.x * bend.y + sin(q.x * 3.0 + twist) * 0.9;
        VERTEX.x += q.y * bend.x;
    }
}

void fragment() {
    vec2 q = span * 2.0 - 1.0;
    vec4 result;
    if (!free_flight) {
        result = texture(TEXTURE, source_uv);
        float fade = (1.0 - smoothstep(0.59, 0.995, abs(q.x))) * (1.0 - smoothstep(0.47, 0.995, abs(q.y)));
        result.rgb += vec3(0.012, 0.009, 0.004) * soft_light * fade;
    } else {
        float arc = q.y - 0.15 * q.x * q.x;
        float u = clamp(0.5 * q.x + 0.5, 0.0, 1.0);
        float vane = 0.76 * pow(max(sin(3.14159 * u), 0.0), 0.68) * (1.22 - 0.52 * u);
        float rib = 0.5 + 0.5 * sin(92.0 * (u - 0.064 * abs(arc)) + 1.91 * sin(13.2 * u));
        float trim = (0.12 + 0.18 * sin(15.7 * u)) * rib;
        float plume = (1.0 - smoothstep(-0.22, 0.12, abs(arc) - vane * (1.0 - trim))) *
                      smoothstep(0.012, 0.14, u) * (1.0 - smoothstep(0.946, 1.0, u));
        float shaft = (1.0 - smoothstep(0.005, 0.14, abs(arc))) * (1.0 - smoothstep(0.31, 0.81, u));
        float alpha = max(0.82 * plume, shaft * 0.66);
        vec3 tint = mix(vec3(0.837, 0.889, 1.0), vec3(1.0), 0.62 + 0.27 * arc + 0.09 * rib);
        result = vec4(tint, alpha * COLOR.a);
    }
    if (wire) {
        float line = 1.0 - smoothstep(0.009, 0.031, abs(q.y));
        result.rgb = mix(result.rgb, vec3(0.15, 0.75, 0.98), 0.84 * line);
    }
    COLOR = result;
}
