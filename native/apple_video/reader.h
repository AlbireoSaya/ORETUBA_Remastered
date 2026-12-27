#pragma once
#include <stddef.h>
#include <stdint.h>

/* Each instance owns a local reader. A successful pull writes directly into a
 * Godot buffer via reserve(), keeping decoded frames out of global storage. */
typedef struct WLReader WLReader;
typedef uint8_t *(*WLReserve)(void *destination, size_t size);
WLReader *wl_open(const char *path, double position, double *duration);
void wl_close(WLReader *reader);
/* Return 1 for data, 0 for no new frame / end of audio, -1 for failure. */
int wl_video(WLReader *reader, double position, WLReserve reserve, void *destination);
int wl_audio(WLReader *reader, WLReserve reserve, void *destination);

/* Check finite bounds before converting timestamps to integer PCM offsets.
 * Allow encoder preroll and one millisecond of presentation-time rounding. */
static inline int wl_timestamp(double value, double duration, double previous) {
    return duration > 0 && duration <= 86400 && value >= -1.0 &&
           value <= duration + .25 && value + .001 >= previous;
}

static inline int wl_pcm_valid(const uint8_t *pcm, size_t length) {
    if (!pcm || !length || length % 8) return 0;
    for (size_t offset=0; offset<length; offset+=4) {
        uint32_t bits;
        __builtin_memcpy(&bits, pcm + offset, 4);
        if ((bits & 0x7f800000u) == 0x7f800000u) return 0;
    }
    return 1;
}

/* RGBA8 with a little-endian width and height suffix. Handle padded BGRA
 * scanlines and all orthogonal rotations/reflections in the track matrix. */
static inline int wl_convert(const uint8_t *base, size_t stride, int w, int h,
                             int a, int b, int c, int d, WLReserve reserve, void *dst) {
    if (!base || !reserve || w <= 0 || h <= 0 || w > 4096 || h > 4096 ||
            stride < (size_t)w * 4 || stride > 65536 ||
            a*a + b*b != 1 || c*c + d*d != 1 || a*c + b*d != 0) return -1;
    uint32_t width = a ? w : h, height = d ? h : w;
    size_t bytes = (size_t)w*h*4;
    uint8_t *buf = reserve(dst, bytes + 8);
    if (!buf) return -1;
    __builtin_memcpy(buf+bytes, &width, 4);
    __builtin_memcpy(buf+bytes+4, &height, 4);
    int x0 = (a < 0 ? w-1 : 0) + (c < 0 ? h-1 : 0);
    int y0 = (b < 0 ? w-1 : 0) + (d < 0 ? h-1 : 0);
    for (int y=0; y<h; ++y) {
        const uint8_t *row = base + stride*y;
        uint8_t *out = buf + 4*((y0+d*y)*(int)width + x0+c*y);
        if (a == 1 && d == 1) {
            for (int x=0; x<w; ++x) {
                uint32_t v;
                __builtin_memcpy(&v, row+4*x, 4);
                v = (__builtin_bswap32(v) >> 8) | 0xff000000u;
                __builtin_memcpy(out+4*x, &v, 4);
            }
            continue;
        }
        int step = 4*(a + b*(int)width);
        for (int x=0; x<w; ++x) {
            uint8_t *pixel = out + step*x;
            pixel[0] = row[4*x+2];
            pixel[1] = row[4*x+1];
            pixel[2] = row[4*x];
            pixel[3] = 255;
        }
    }
    return 1;
}
