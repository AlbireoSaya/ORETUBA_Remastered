shader_type canvas_item;
render_mode unshaded;

uniform vec2 origin;
uniform float angle;
uniform float smile;
uniform int person;
uniform bool wire;
varying vec2 q;

void vertex() {
    q = VERTEX;
}

void fragment() {
    vec2 lip = q;
    float s = smile;
    float mask = 1.0 - smoothstep(0.74, 1.0, length(q / vec2(16.0, 13.0)));
    if (person == 0) {
        // The centre girl starts with her mouth already open. Keep the top
        // lip attached and change the opening as the chin relaxes.
        lip.x /= 1.0 + 0.13 * s;
        lip.y = (lip.y + 5.2 - s * 1.51 * smoothstep(1.6, 10.9, abs(q.x))) / (1.0 + 0.16 * s) - 5.2;
    } else if (person == 1) {
        lip.x /= 1.0 + 0.26 * s;
        lip.y += s * (smoothstep(0.0, 6.0, abs(q.x)) * 2.4 - 0.68);
    } else {
        lip.x /= 1.0 + 0.56 * s;
        lip.y += s * (smoothstep(0.0, 4.5, abs(q.x)) * 1.66 - 0.41);
    }
    vec2 d = (lip - q) * mask;
    vec2 offset = vec2(cos(angle) * d.x - sin(angle) * d.y, sin(angle) * d.x + cos(angle) * d.y);
    vec4 art = texture(TEXTURE, UV + offset * TEXTURE_PIXEL_SIZE);
    if (person == 2 || person == 3) {
        float span = person == 2 ? 4.4 : 5.5;
        float u = (q.x - origin.x) / span;
        float v = q.y - origin.y + s * (1.09 * u * u - 0.32);
        v -= u * (person == 2 ? 0.92 : -0.33) * (1.0 - s);
        float pencil = (1.0 - smoothstep(0.16, 1.06, abs(v))) * (1.0 - smoothstep(0.59, 1.0, abs(u)));
        art.rgb = mix(art.rgb, vec3(0.674, 0.258, 0.211), pencil * 0.81 * s);
    }
    if (wire) {
        float guide = 1.0 - smoothstep(0.0, 0.88, abs(length(q - origin) - 8.5));
        art.rgb = mix(art.rgb, vec3(0.13, 0.94, 0.81), guide);
    }
    COLOR = art;
}
