/* Linux-only stand-in. Never linked into the Apple builds. */
#include "reader.h"
#include <assert.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

struct WLReader { int video, audio, fail_video, fail_audio; };
static int active;

__attribute__((destructor)) static void check_closed(void) { assert(active == 0); }

static void test_values(void) {
    assert(wl_timestamp(-.021, .6, -1));
    assert(wl_timestamp(.2, .6, .2));
    assert(!wl_timestamp(NAN, .6, 0));
    assert(!wl_timestamp(INFINITY, .6, 0));
    assert(!wl_timestamp(2, .6, 0));
    assert(!wl_timestamp(.1, .6, .5));
    assert(!wl_timestamp(-9, .6, 0));
    float values[2] = {0, 0};
    assert(wl_pcm_valid((uint8_t *)values, sizeof values));
    values[0] = NAN;
    assert(!wl_pcm_valid((uint8_t *)values, sizeof values));
    values[0] = -INFINITY;
    assert(!wl_pcm_valid((uint8_t *)values, sizeof values));
}

static uint8_t *reserve_small(void *buffer, size_t size) {
    assert(size == 8 + 3*2*4);
    return buffer;
}

static void test_rotation(void) {
    const uint8_t rows[2][16] = {
        {10,20,1,0, 10,20,2,0, 10,20,3,0},
        {10,20,4,0, 10,20,5,0, 10,20,6,0},
    };
    const int transforms[][4] = {{1,0,0,1},{0,1,-1,0},{-1,0,0,-1},{0,-1,1,0},
                                   {-1,0,0,1},{0,-1,-1,0},{1,0,0,-1},{0,1,1,0}};
    const char *expected[] = {"123456","415263","654321","362514","321654","635241","456123","142536"};
    for (int i=0; i<8; ++i) {
        uint8_t packet[32] = {0};
        const int *t = transforms[i];
        assert(wl_convert(rows[0], 16, 3, 2, t[0], t[1], t[2], t[3], reserve_small, packet) == 1);
        assert(packet[24] == (i%2 ? 2:3) && packet[28] == (i%2 ? 3:2));
        for (int j=0; j<6; ++j) {
            assert(packet[4*j] == expected[i][j]-'0');
            assert(packet[1+4*j] == 20 && packet[2+4*j] == 10 && packet[3+4*j] == 255);
        }
    }
}

WLReader *wl_open(const char *path, double position, double *duration) {
    if (!strstr(path, "色块.mp4") || position >= .6) return NULL;
    test_rotation();
    test_values();
    WLReader *s = calloc(1, sizeof *s);
    ++active;
    s->fail_video = strstr(path, "bad-video-") != NULL;
    s->fail_audio = strstr(path, "bad-audio-") != NULL;
    s->video = -1;
    s->audio = (int)(position * 48000);
    *duration = .6;
    return s;
}

void wl_close(WLReader *s) { assert(s && active > 0); --active; free(s); }

int wl_video(WLReader *s, double position, WLReserve reserve, void *dst) {
    if (s->fail_video && position > .15) return -1;
    int frame = (int)(position*24);
    if (frame == s->video) return 0;
    s->video = frame;
    uint8_t bgra[48][64*4+8];
    memset(bgra, frame*10, sizeof bgra);
    return wl_convert(bgra[0], 64*4+8, 64, 48, 1,0,0,1, reserve, dst);
}

int wl_audio(WLReader *s, WLReserve reserve, void *dst) {
    if (s->fail_audio && s->audio >= 4800) return -1;
    if (s->audio >= 28800) return 0;
    s->audio += 960;
    memset(reserve(dst, 960*8), 0, 960*8);
    return 1;
}
