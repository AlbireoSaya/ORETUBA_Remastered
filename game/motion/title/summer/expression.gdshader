shader_type canvas_item;
render_mode unshaded;

uniform sampler2D original : source_color, filter_linear, repeat_disable;
uniform sampler2D thoughtful : source_color, filter_linear, repeat_disable;
uniform sampler2D laughing : source_color, filter_linear, repeat_disable;

uniform vec2 gaze;
uniform float blink;
uniform float smile;
uniform float joy;
uniform float quiet;
uniform bool show_rails;
varying vec2 paper;

const vec2 inv_size = vec2(1.0 / 800.0, 1.0 / 600.0);
const vec2 along = vec2(0.789352, -0.61394);
const vec2 down = vec2(0.61394, 0.789352);

void vertex() {
    paper = VERTEX;
}

vec2 local_coord(vec2 p) {
    return vec2(dot(p, along), dot(p, down));
}

vec2 uv_from(vec2 pivot, vec2 coord) {
    return (pivot + coord.x * along + coord.y * down) * inv_size;
}

vec3 eye_at(vec2 p, vec2 pivot, bool far_eye, vec3 base) {
    vec2 q = local_coord(p - pivot);
    float x = q.x;
    float v = q.y;
    float amount = max(blink, joy);
    float watch = 1.0 - smoothstep(0.16, 0.79, amount);

    // Only sample the iris through the opening. Keep the lower line and
    // fringe attached to the face. Both highlights travel with the iris.
    float radius = abs(x - (far_eye ? -1.7 : 1.1));
    float pupil = (1.0 - smoothstep(8.4, 11.8, radius)) *
                  (1.0 - smoothstep(5.8, 8.3, abs(v)));
    vec2 look = gaze * vec2(1.44, 0.95) * pupil * watch;

    // Infer the lower edge of the top lash from the two inked silhouettes.
    // Travel is measured perpendicular to the tilted eye line.
    float xu = x + (far_eye ? 4.3 : -0.3);
    float xb = x + (far_eye ? 4.6 : -4.1);
    float opened = (far_eye ? -7.6 : -6.4) + 0.0295 * xu * xu;
    float closed = (far_eye ? 2.35 : 4.55) + 0.0218 * xb * xb;
    float span = 1.0 - smoothstep(10.9, 16.7, abs(x));
    // Ordinary blinks land lower and flatter. During a laugh the untouched
    // closed drawing supplies the lifted cheeks, lids and brows.
    float relaxed = 8.43 + (far_eye ? 0.055 : -0.045) * x - 0.0045 * x * x;
    float bend = span * (relaxed - closed) * (1.0 - smoothstep(0.0, 0.95, joy));
    float target = closed + bend;
    float travel = clamp(amount / 0.93, 0.0, 1.0);
    float edge = mix(opened, target, travel);
    float warp = (edge - closed) * (1.0 - smoothstep(11.2, 17.2, abs(x)));
    // Piecewise affine mapping on either side of the lashes. Even at full
    // travel the lower fringe and the brow cannot fold back on themselves.
    float near_lash = clamp((v + 17.6) / max(1.0, edge + 13.2), 0.0, 1.0) *
                      clamp((16.4 - v) / max(1.0, 15.7 - edge), 0.0, 1.0);
    vec2 lid_uv = uv_from(pivot, vec2(x, v - warp * near_lash));
    vec3 lid = texture(laughing, lid_uv).rgb;

    // A sliding matte hides the iris. The aperture closes from above, with
    // a much smaller lift below. No translucent double exposure of irises.
    float lower_rest = 12.0 - 0.009 * x * x;
    float lower = mix(lower_rest, target, smoothstep(0.44, 0.93, amount));
    float lift = (lower_rest - lower) * smoothstep(lower - 7.5, lower, v);
    vec3 open_eye = texture(original, (p - look + down * lift) * inv_size).rgb;
    float window = smoothstep(edge - 1.3, edge + 0.05, v) *
                   (1.0 - smoothstep(lower - 0.22, lower + 1.05, v));
    window *= 1.0 - smoothstep(0.81, 0.93, amount);
    vec3 expression = mix(lid, open_eye, window);
    expression = mix(open_eye, expression, smoothstep(0.0, 0.13, amount));
    // Pin the bangs outside the lid. Preserve the original brow on a short
    // blink while allowing the authored brow lift in ASU21B.
    float eye_zone = (1.0 - smoothstep(16.7, 20.0, abs(x))) *
                     smoothstep(-17.0, -12.3, v) * (1.0 - smoothstep(12.1, 15.8, v));
    vec3 result = mix(base, expression, eye_zone);
    if (show_rails) {
        float ring = 1.0 - smoothstep(0.16, 0.43, abs(length(q / vec2(1.35, 1.0)) - 12.8));
        float line = (1.0 - smoothstep(0.12, 0.45, abs(v - edge))) *
                     (1.0 - smoothstep(12.6, 13.3, abs(x)));
        result = mix(result, vec3(0.10, 0.97, 0.86), 0.88 * max(ring, line));
    }
    return result;
}

vec3 mouth_at(vec2 p, vec3 base) {
    const vec2 pivot = vec2(245.2, 148.8);
    vec2 q = local_coord(p - pivot);
    float u = q.x;
    float v = q.y;
    float zone = (1.0 - smoothstep(9.6, 12.0, abs(u))) *
                 smoothstep(-5.7, -3.0, v) * (1.0 - smoothstep(9.5, 12.0, v));
    float smile_size = smile * (1.0 - joy);
    float width = mix(6.82 + 1.14 * smile_size, 3.87, quiet);
    width = mix(width, 7.53, joy);
    float a = u / width;
    float smile_line = 1.08 - a * a * (1.06 + 0.91 * smile_size);
    float soft_line = 2.56 + 0.37 * a * a;
    float curve = mix(smile_line, soft_line, quiet);
    float laugh_line = -0.65 + 0.64 * a * a;
    curve = mix(curve, laugh_line, joy);
    // Register the three lip contours to the same curve before introducing
    // another drawing. This keeps one continuous ink line at low openness.
    float nv = v - curve;
    vec2 smiling = vec2(a * 6.82, nv + 1.08 - 1.06 * a * a);
    vec2 soft = vec2(a * 3.87, nv + soft_line);
    vec3 lips = mix(texture(original, uv_from(pivot, smiling)).rgb,
                    texture(thoughtful, uv_from(pivot, soft)).rgb, quiet);
    float opening = max(0.14, joy);
    vec2 laugh_q = vec2(a * 7.53, clamp(nv / opening + laugh_line, -4.0, 10.5));
    vec3 laugh = texture(laughing, uv_from(pivot, laugh_q)).rgb;
    lips = mix(lips, laugh, smoothstep(0.035, 0.295, joy));
    return mix(base, lips, zone);
}

void fragment() {
    vec2 p = paper;
    vec3 normal = texture(original, p * inv_size).rgb;
    vec3 happy = texture(laughing, p * inv_size).rgb;
    vec3 base = mix(normal, happy, smoothstep(0.1, 0.93, joy));
    if (distance(p, vec2(202.0, 144.0)) < 26.0) {
        base = eye_at(p, vec2(202.0, 144.0), false, base);
    } else if (distance(p, vec2(247.0, 109.0)) < 26.0) {
        base = eye_at(p, vec2(247.0, 109.0), true, base);
    } else if (distance(p, vec2(245.2, 148.8)) < 17.5) {
        base = mouth_at(p, base);
    }
    // At full joy use the authored pixels exactly, including tiny changes
    // in the creases and lashes. The debug guide stays visible.
    if (!show_rails) {
        base = mix(base, happy, smoothstep(0.94, 1.0, joy));
    }
    COLOR = vec4(base, 1.0);
}
