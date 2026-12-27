#include "reader.h"
#ifdef WL_CROSS
#include "cross_api.h"
#else
#import <AVFoundation/AVFoundation.h>
#import <CoreVideo/CoreVideo.h>
#import <CoreMedia/CoreMedia.h>
#endif

#if !__has_feature(objc_arc)
#error "Compile reader.m with Objective-C ARC."
#endif

struct WLReader {
    AVAssetReader *reader;
    AVAssetReaderOutput *video, *audio;
    CMSampleBufferRef pending, held;
    CVPixelBufferRef locked;
    int a, b, c, d, started, ended, failed;
    double duration, videoPTS, audioPTS;
    int64_t audioPosition;
};

/* Detach ownership first. An exception during one release must not prevent
 * the other releases, or cause the same reference to be released twice. */
static int release_sample(CMSampleBufferRef *slot) {
    CMSampleBufferRef sample = *slot;
    if (!sample) return 1;
    *slot = NULL;
    @try { CFRelease(sample); }
    @catch (...) { return 0; }
    return 1;
}

static int unlock_pixels(WLReader *s) {
    CVPixelBufferRef pixels = s->locked;
    if (!pixels) return 1;
    s->locked = NULL;
    @try { return CVPixelBufferUnlockBaseAddress(pixels, kCVPixelBufferLock_ReadOnly) == 0; }
    @catch (...) { return 0; }
}

static void retire(WLReader *s) {
    s->failed = 1;
    unlock_pixels(s);
    release_sample(&s->held);
    release_sample(&s->pending);
    @try {
        if ([s->reader status] == AVAssetReaderStatusReading) [s->reader cancelReading];
    } @catch (...) {}
    @try { s->audio = nil; } @catch (...) {}
    @try { s->video = nil; } @catch (...) {}
    @try { s->reader = nil; } @catch (...) {}
}

void wl_close(WLReader *s) {
    if (!s) return;
    @try { @autoreleasepool { if (!s->failed) retire(s); } }
    @catch (...) {} // Includes exceptions while draining the autorelease pool.
    free(s);
}

static int seconds(CMTime t, double *out) {
    if (!(t.flags & kCMTimeFlags_Valid) || (t.flags & kCMTimeFlags_ImpliedValueFlagsMask) ||
            t.timescale <= 0 || t.epoch != 0) return 0;
    *out = CMTimeGetSeconds(t);
    return __builtin_isfinite(*out);
}

static int timestamp(CMSampleBufferRef sample, double duration, double *previous) {
    double value;
    if (!seconds(CMSampleBufferGetPresentationTimeStamp(sample), &value) ||
            !wl_timestamp(value, duration, *previous)) return 0;
    *previous = value;
    return 1;
}

static int axis(double v) {
    if (v >= -.0001 && v <= .0001) return 0;
    if (v >= .9999 && v <= 1.0001) return 1;
    if (v >= -1.0001 && v <= -.9999) return -1;
    return 2; // arbitrary scaling/shearing is unsupported
}

static int configure(WLReader *s, const char *path, double position, double *duration) {
    NSString *filename = [NSString stringWithUTF8String:path];
    if (!filename) return 0;
    AVURLAsset *asset = [AVURLAsset URLAssetWithURL:[NSURL fileURLWithPath:filename] options:nil];
    AVAssetTrack *video = [[asset tracksWithMediaType:AVMediaTypeVideo] firstObject];
    AVAssetTrack *audio = [[asset tracksWithMediaType:AVMediaTypeAudio] firstObject];
    if (!video) return 0;
    if (!seconds([asset duration], duration) || !(*duration > position && *duration <= 86400)) return 0;
    s->duration = *duration;
    s->videoPTS = s->audioPTS = -1.0;
    CGAffineTransform t = [video preferredTransform];
    s->a = axis(t.a); s->b = axis(t.b); s->c = axis(t.c); s->d = axis(t.d);
    s->reader = [[AVAssetReader alloc] initWithAsset:asset error:NULL];
    s->video = [[AVAssetReaderTrackOutput alloc] initWithTrack:video outputSettings:@{
        (__bridge NSString *)kCVPixelBufferPixelFormatTypeKey: @((int)kCVPixelFormatType_32BGRA)
    }];
    if (!s->reader || !s->video || ![s->reader canAddOutput:s->video]) return 0;
    [s->video setAlwaysCopiesSampleData:0];
    [s->reader addOutput:s->video];
    if (audio) {
        s->audio = [[AVAssetReaderAudioMixOutput alloc] initWithAudioTracks:@[audio] audioSettings:@{
            AVFormatIDKey: @((int)kAudioFormatLinearPCM), AVSampleRateKey: @48000,
            AVNumberOfChannelsKey: @2, AVLinearPCMIsFloatKey: @((BOOL)1),
            AVLinearPCMBitDepthKey: @32, AVLinearPCMIsBigEndianKey: @((BOOL)0),
            AVLinearPCMIsNonInterleaved: @((BOOL)0)
        }];
        if (!s->audio || ![s->reader canAddOutput:s->audio]) return 0;
        [s->reader addOutput:s->audio];
    }
    if (position > 0) {
        CMTimeRange range = {CMTimeMakeWithSeconds(position, 60000),
                             CMTimeMakeWithSeconds(*duration - position, 60000)};
        [s->reader setTimeRange:range];
    }
    s->audioPosition = (int64_t)(position * 48000 + 0.5);
    return [s->reader startReading];
}

WLReader *wl_open(const char *path, double position, double *duration) {
    if (!path || !duration || !(position >= 0 && position < 86400)) return NULL;
    WLReader *s = calloc(1, sizeof *s);
    if (!s) return NULL;
    int ok = 0;
    @try {
        @autoreleasepool {
            @try { ok = configure(s, path, position, duration); }
            @catch (...) { ok = 0; }
        }
    } @catch (...) { ok = 0; }
    if (ok) return s;
    wl_close(s);
    return NULL;
}

static int read_video(WLReader *s, double position, WLReserve reserve, void *dst) {
    if (!(position >= 0 && position <= s->duration)) return -1;
    // Keep one future sample and drop frames already late after a stall.
    for (int i=0; !s->ended && i<60; ++i) {
        if (!s->pending) {
            s->pending = [s->video copyNextSampleBuffer];
            if (!s->pending) { s->ended = 1; break; }
            if (!timestamp(s->pending, s->duration, &s->videoPTS)) return -1;
        }
        if (s->started && s->videoPTS > position + .0005) break;
        if (!release_sample(&s->held)) return -1;
        s->held = s->pending;
        s->pending = NULL;
        s->started = 1;
    }
    if (!s->held) return s->started ? 0 : -1;
    CVPixelBufferRef pixels = CMSampleBufferGetImageBuffer(s->held);
    if (!pixels || CVPixelBufferGetPixelFormatType(pixels) != kCVPixelFormatType_32BGRA ||
            CVPixelBufferGetWidth(pixels) > 4096 || CVPixelBufferGetHeight(pixels) > 4096 ||
            CVPixelBufferLockBaseAddress(pixels, kCVPixelBufferLock_ReadOnly) != 0) return -1;
    s->locked = pixels;
    return wl_convert(CVPixelBufferGetBaseAddress(pixels), CVPixelBufferGetBytesPerRow(pixels),
                      (int)CVPixelBufferGetWidth(pixels), (int)CVPixelBufferGetHeight(pixels),
                      s->a, s->b, s->c, s->d, reserve, dst);
}

static int read_audio(WLReader *s, WLReserve reserve, void *dst) {
    if (!s->audio) return 0;
    for (int i=0; i<64; ++i) {
        s->held = [s->audio copyNextSampleBuffer];
        if (!s->held) return 0;
        if (!timestamp(s->held, s->duration, &s->audioPTS)) return -1;
        CMBlockBufferRef block = CMSampleBufferGetDataBuffer(s->held);
        size_t length = block ? CMBlockBufferGetDataLength(block) : 0;
        if (!length || length > 1024*1024 || length%8 ||
                CMSampleBufferGetNumSamples(s->held) != (long)(length/8)) return -1;
        // Align PCM to the movie clock, including track padding and seek preroll.
        int64_t at = (int64_t)(s->audioPTS*48000 + (s->audioPTS < 0 ? -.5 : .5));
        int64_t gap = at - s->audioPosition;
        if (gap > 48000*10) return -1;
        size_t skip = gap < 0 ? (size_t)(-gap)*8 : 0;
        size_t pad = gap > 0 ? (size_t)gap*8 : 0;
        if (skip >= length) {
            if (!release_sample(&s->held)) return -1;
            continue;
        }
        uint8_t *pcm = reserve(dst, pad + length - skip);
        if (!pcm) return -1;
        if (pad) __builtin_memset(pcm, 0, pad);
        if (CMBlockBufferCopyDataBytes(block, skip, length - skip, pcm + pad) != 0 ||
                !wl_pcm_valid(pcm + pad, length - skip)) return -1;
        s->audioPosition += (pad + length - skip)/8;
        return 1;
    }
    return -1;
}

static int healthy(WLReader *s) {
    long status = [s->reader status];
    return status == AVAssetReaderStatusReading || status == AVAssetReaderStatusCompleted;
}

/* Both entry points use the same exception boundary. The current sample
 * and pixel lock live on the reader so even a throwing conversion can be
 * unwound. A failed/cancelled reader must not look like a normal EOF. */
static int pull(WLReader *s, int video, double position, WLReserve reserve, void *dst) {
    if (!s || s->failed || !reserve) return -1;
    int result = -1;
    @try {
        @autoreleasepool {
            @try {
                if (healthy(s)) {
                    result = video ? read_video(s, position, reserve, dst) : read_audio(s, reserve, dst);
                    if (!healthy(s)) result = -1;
                }
            } @catch (...) { result = -1; }
            if (!unlock_pixels(s)) result = -1;
            if (!release_sample(&s->held)) result = -1;
            if (result < 0) retire(s);
        }
    } @catch (...) { result = -1; }
    return result;
}

int wl_video(WLReader *s, double position, WLReserve reserve, void *dst) {
    return pull(s, 1, position, reserve, dst);
}

int wl_audio(WLReader *s, WLReserve reserve, void *dst) {
    return pull(s, 0, 0, reserve, dst);
}
