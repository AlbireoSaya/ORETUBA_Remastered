shader_type canvas_item;
render_mode unshaded;

// Local units are texels on the 1600 x 1200 drawing, in each face's own axes.
uniform sampler2D contour : filter_linear, repeat_disable;
uniform int eye;
uniform float angle;
uniform vec2 gaze;
uniform float blink;
uniform float smile;
uniform vec2 glint;
uniform vec2 limits;
uniform vec2 iris;
uniform bool wire;
varying vec2 q;

void vertex() {
    q = VERTEX;
}

vec2 turn(vec2 d) {
    float c = cos(angle);
    float s = sin(angle);
    return vec2(c * d.x - s * d.y, s * d.x + c * d.y);
}

float under(float d) {
    return 1.0 - smoothstep(-0.71, 0.71, d);
}

// The original top lash interrupts the line of each lock. Continue from
// hand-measured roots, tapering towards the visible temple or brow.
vec3 lock(vec3 color, vec4 root, float tip, vec3 ink) {
    float u = clamp((q.y - root.z) / (root.w - root.z), 0.0, 1.0);
    vec2 sides = mix(root.xy, vec2(tip), u * (0.65 + 0.35 * u));
    float room = min(q.x - sides.x, sides.y - q.x);
    float weight = smoothstep(-0.8, 0.69, room) * (1.0 - smoothstep(root.w - 1.3, root.w + 0.23, q.y));
    float wash = 0.58 + 0.46 * smoothstep(-0.15, 1.86, room);
    float rim = (1.0 - smoothstep(0.0, 2.7, abs(q.x - sides.y - 0.75))) * (1.0 - u);
    return mix(color - vec3(0.001, 0.061, 0.047) * rim, ink * wash, weight);
}

vec3 bridge(vec3 c) {
    vec3 ash = vec3(0.256, 0.207, 0.243);
    vec3 dark = vec3(0.144, 0.143, 0.212);
    vec3 chestnut = vec3(0.435, 0.313, 0.323);
    vec3 umber = vec3(0.255, 0.173, 0.205);
    if (eye == 0) {
        c = lock(c, vec4(-12.9, -9.3, -19.5, -4.7), -7.2, ash);
        c = lock(c, vec4(9.3, 12.9, -20.1, -8.5), 9.9, ash);
    } else if (eye == 1) {
        c = lock(c, vec4(-17.4, -14.3, -20.0, -5.1), -20.1, ash);
        c = lock(c, vec4(-9.1, -1.4, -20.5, -3.9), -12.8, ash);
        c = lock(c, vec4(1.1, 8.7, -21.4, -4.6), -0.2, ash);
        c = lock(c, vec4(12.5, 22.2, -17.5, -1.9), 11.5, ash);
    } else if (eye == 2) {
        c = lock(c, vec4(-14.6, -3.8, -17.3, 3.3), -7.1, dark);
        c = lock(c, vec4(0.3, 7.1, -17.7, -3.6), 7.4, dark);
        c = lock(c, vec4(9.9, 17.5, -17.8, -4.1), 17.8, dark);
        c = lock(c, vec4(-25.1, -18.4, -9.8, 9.0), -16.8, dark);
    } else if (eye == 3) {
        c = lock(c, vec4(-20.0, -15.8, -18.8, -4.2), -22.2, dark);
        c = lock(c, vec4(-11.3, -4.6, -18.1, -3.5), -13.4, dark);
        c = lock(c, vec4(-1.4, 9.7, -18.4, -0.5), -0.4, dark);
        c = lock(c, vec4(14.4, 21.6, -16.1, 3.7), 13.1, dark);
    } else if (eye == 4) {
        c = lock(c, vec4(-11.5, -4.8, -18.0, -6.3), -3.7, chestnut);
        c = lock(c, vec4(0.7, 6.8, -18.7, -6.0), 9.1, chestnut);
    } else if (eye == 5) {
        c = lock(c, vec4(-17.5, -6.8, -17.7, -2.7), -19.5, chestnut);
        c = lock(c, vec4(1.2, 7.3, -17.8, -5.7), 1.1, chestnut);
    } else if (eye == 6) {
        c = lock(c, vec4(-21.5, -14.2, -11.3, 4.8), -12.4, umber);
        c = lock(c, vec4(-8.1, -1.3, -18.1, -3.9), -1.8, umber);
        c = lock(c, vec4(13.7, 16.1, -17.9, -6.2), 13.8, umber);
        c = lock(c, vec4(22.0, 27.8, -15.2, -0.2), 23.5, umber);
    } else {
        c = lock(c, vec4(-9.3, 0.4, -19.0, -3.4), -13.9, umber);
        c = lock(c, vec4(4.1, 7.0, -19.3, -5.9), 0.8, umber);
        c = lock(c, vec4(11.6, 15.7, -18.8, -4.6), 9.2, umber);
        c = lock(c, vec4(18.3, 22.3, -12.5, 0.4), 15.1, umber);
    }
    return c;
}

void fragment() {
    vec4 profile = texture(contour, vec2((q.x + 32.5) / 64.0, 0.5));
    float x = q.x;
    float y = q.y;
    float u = (2.0 * x - limits.x - limits.y) / (limits.y - limits.x);
    float side = (eye % 2 == 0) ? -1.0 : 1.0;
    float width = abs(u);
    float support = 1.0 - smoothstep(0.97, 1.07, width);
    float edge = smoothstep(-1.6, -0.23, y - profile.x);
    float mask = edge * under(y - profile.z - 0.95) * support;

    float open_x = 1.0 - smoothstep(0.67, 1.09, abs(x - iris.x) / iris.y);
    float open_y = smoothstep(-0.1, 4.85, y - profile.y) * (1.0 - smoothstep(7.0, 13.0, y));
    vec2 move = gaze * vec2(1.96, 1.37) * open_x * open_y * (1.0 - smoothstep(0.24, 0.88, blink));
    float light = length((q - move - glint) / vec2(3.3, 2.65));
    move *= 0.78 + 0.22 * smoothstep(0.35, 1.12, light);

    // Close from above; the iris remains circular until covered. Only the
    // lower line travels up to meet the upper lashes in the last third.
    float seam = 9.6 - 4.3 * u * u - 0.43 * side * u;
    seam = mix(seam, 3.4 + 3.25 * u * u, 0.66 * smile);
    float ends = 1.0 - smoothstep(0.64, 1.05, width);
    float taper = (1.0 - 0.19 * width * width) * (0.13 + 0.87 * ends);
    float stroke = mix(profile.y - profile.x, 3.83 * taper, blink);
    float low = mix(profile.y, seam + 0.51 * stroke, blink);
    float high = low - stroke;
    float meeting = smoothstep(0.42, 0.945, blink);
    float base = profile.z - 0.48;
    float lower = mix(base - 0.88 * smile, seam + 0.85, meeting);
    float lift = max(0.0, base - lower) * smoothstep(lower - 8.5, lower, y);
    move.y -= lift * support * (1.0 - smoothstep(16.5, 21.5, y));
    vec3 original = texture(TEXTURE, UV - turn(move) * TEXTURE_PIXEL_SIZE).rgb;
    original += vec3(0.072, 0.054, 0.046) * (1.0 - smoothstep(0.32, 1.0, light)) * length(gaze);

    // Match the light on each side of the face. The old outline is fully
    // covered, including the pointed ends tucked under the hair.
    float shade = smoothstep(-18.0, 17.0, x);
    vec3 skin = mix(vec3(1.0, 0.918, 0.816), vec3(1.0, 0.965, 0.866), shade);
    if (side > 0.0) {
        skin = mix(vec3(1.0, 0.946, 0.854), vec3(1.0, 0.839, 0.713), shade);
    }
    float brow = 1.0 - smoothstep(-17.0, 3.8, y + side * x * 0.048);
    skin -= vec3(0.015, 0.069, 0.075) * brow;
    float fold = abs(y - high + 4.62 + 0.51 * u * u);
    skin -= vec3(0.035, 0.153, 0.146) * (1.0 - smoothstep(0.0, 1.12, fold)) * ends * blink;
    vec3 plate = bridge(skin);
    float visible = smoothstep(low - 1.0, low + 0.18, y) * under(y - lower - 0.76);
    visible *= 1.0 - smoothstep(0.835, 0.961, blink);
    visible *= 1.0 - smoothstep(0.775, 1.01, width);
    float replace = smoothstep(0.0, 0.105, blink);
    vec3 result = mix(original, plate, mask * replace * (1.0 - visible));
    // A tapered warm fringe with two short brush tips at the temple.
    float ink = under(max(high - y, y - low)) * (1.0 - smoothstep(0.86, 1.035, width));
    float temple = u * side;
    float f = y - low;
    float barb = under(abs(f - 0.32 - (temple - 0.74) * 14.0) - 0.39);
    barb = max(barb, under(abs(f + 0.11 - (temple - 0.65) * 14.5) - 0.28) * 0.77);
    barb *= smoothstep(0.61, 0.77, temple) * (1.0 - smoothstep(0.842, 1.008, temple));
    ink = max(ink, barb);
    vec3 line = mix(vec3(0.031, 0.014, 0.043), vec3(0.34, 0.186, 0.195), 0.76 * smoothstep(0.52, 1.04, width));
    float sparkle = length(vec2((u + 0.21) * 12.0, (y - high - 1.27) * 1.48));
    line += vec3(0.34, 0.29, 0.27) * (1.0 - smoothstep(0.14, 1.0, sparkle)) * blink;
    result = mix(result, line, replace * ink);
    if (wire) {
        float guide = max(under(abs(y - high) - 0.24), under(abs(y - low) - 0.24)) * support;
        guide = max(guide, under(abs(length(q - glint - move) - 3.6) - 0.1));
        result = mix(result, vec3(0.10, 0.94, 0.79), guide);
    }
    COLOR = vec4(result, 1.0);
}
