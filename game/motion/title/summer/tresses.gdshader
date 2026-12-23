shader_type canvas_item;
render_mode unshaded;

// UV is a signed transverse travel limit (px) and phase (radians). The
// stationary outer rails provide material to reveal behind the moving locks.
uniform sampler2D original : source_color, filter_linear, repeat_disable;
uniform sampler2D limits : filter_linear, repeat_disable;
uniform vec2 axis;
uniform float elapsed;
uniform float force;
uniform bool show_rails = false;
uniform bool leaves_lifted = false;
varying vec2 rest_coord;
varying vec2 live_coord;

void vertex() {
    rest_coord = VERTEX;
    float phi = UV.y;
    float roll = 0.90 + 0.29 * sin(1.63 * elapsed - phi)
                      + 0.19 * sin(2.76 * elapsed - phi * 1.71 + 0.84)
                      + 0.085 * sin(4.79 * elapsed - phi * 2.13);
    VERTEX += axis * UV.x * tanh(force * roll);
    live_coord = VERTEX;
}

float leaf(vec3 c, vec2 xy) {
    bool on_leaf = (xy.x < 82.0 && xy.y > 551.0 && xy.y < 574.0)
            || (xy.x > 91.0 && xy.x < 137.0 && xy.y > 518.0 && xy.y < 548.0)
            || (xy.x > 602.0 && xy.x < 620.0 && xy.y > 86.0 && xy.y < 115.0)
            || (xy.x > 726.0 && xy.x < 778.0 && xy.y > 271.0 && xy.y < 300.0);
    return on_leaf ? smoothstep(0.012, 0.079, min(c.g - c.r, c.g - c.b)) : 0.0;
}

float hair(vec3 c) {
    float ink = 1.0 - smoothstep(0.355, 0.455, max(max(c.r, c.g), c.b));
    return max(ink, smoothstep(0.004, 0.035, c.r - c.g));
}

float support_at(vec2 uv, vec3 c, vec2 step_uv) {
    // Carry the blue-tinted antialiased pixels on both sides of the ink.
    // Testing just the center texel leaves one dark line at its old position.
    float a = hair(texture(original, uv - step_uv).rgb);
    float b = hair(texture(original, uv + step_uv).rgb);
    return max(hair(c), max(a, b));
}

void fragment() {
    const vec2 scale = vec2(1.0 / 800.0, 1.0 / 600.0);
    vec4 carry = texture(original, rest_coord * scale);
    vec4 still = texture(original, live_coord * scale);
    // Paint only hair and the strips it has actually uncovered. Details in
    // the trees and sky stay in screen space even between adjacent locks.
    vec2 kernel = 0.98 * axis * scale;
    float new_ink = support_at(rest_coord * scale, carry.rgb, kernel);
    float coverage = max(support_at(live_coord * scale, still.rgb, kernel), new_ink);
    if (axis.x > 0.5 && live_coord.y > 241.0 && live_coord.y < 549.0) {
        // Sky seen through the old filament is independent of wind speed.
        // Restore it from the stationary sides; preserve the anti-aliased
        // ink of the displaced strand as it passes back over this strip.
        vec2 span = texture(limits, vec2(0.5, live_coord.y * scale.y)).rg;
        float across = smoothstep(span.x - 1.0, span.y + 1.0, live_coord.x);
        float fill = smoothstep(-1.1, 0.1, min(live_coord.x - span.x, span.y - live_coord.x));
        float near_sky = smoothstep(241.0, 261.0, live_coord.y) *
                         (1.0 - smoothstep(520.0, 549.0, live_coord.y));
        if (fill > 0.0) {
            vec3 lo = texture(original, vec2(span.x - 1.0, live_coord.y) * scale).rgb;
            vec3 hi = texture(original, vec2(span.y + 1.0, live_coord.y) * scale).rgb;
            carry.rgb = mix(carry.rgb, mix(lo, hi, across), (1.0 - new_ink) * fill * near_sky);
        }
    }
    // The hairline emerging below the crossing is less than a texel wide.
    float filament = smoothstep(696.0, 703.0, rest_coord.x) *
                     (1.0 - smoothstep(723.0, 728.0, rest_coord.x)) *
                     smoothstep(113.0, 121.0, rest_coord.y) *
                     (1.0 - smoothstep(147.0, 151.0, rest_coord.y));
    coverage = max(coverage, filament);
    // The tips against the green hill become thinner than a source pixel.
    // Their fully anchored outer rails define the matte more accurately.
    if (live_coord.x > 725.0 && live_coord.y > 348.0) {
        coverage = 1.0;
    }
    // A leaf crossing a lock is in front of it. Avoid transporting leaf
    // pixels into a second, displaced silhouette.
    if (!leaves_lifted) {
        coverage *= 1.0 - max(leaf(still.rgb, live_coord), leaf(carry.rgb, rest_coord));
    }
    COLOR = show_rails ? vec4(0.26, 1.0, 0.88, 0.83) : vec4(carry.rgb, coverage);
}
