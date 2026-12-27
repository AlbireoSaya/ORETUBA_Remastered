/* Standalone Xcode test. Include the implementation to inspect private
 * ownership after an injected exception, without adding production hooks. */
#import "reader.m"

static int throws, cancels;

static uint8_t *throw_during_copy(void *dst, size_t length) {
    (void)dst; (void)length;
    ++throws;
    @throw @"synthetic buffer exception";
}

@interface FailingCancel : NSObject
@end
@implementation FailingCancel
- (long)status { return AVAssetReaderStatusReading; }
- (void)cancelReading {
    ++cancels;
    @throw @"synthetic cancellation exception";
}
@end

static int check_pull(const char *path, int video) {
    double duration = 0;
    WLReader *s = wl_open(path, 0, &duration);
    if (!s) return 0;
    int result = video ? wl_video(s, 0, throw_during_copy, NULL) : wl_audio(s, throw_during_copy, NULL);
    int released = result < 0 && s->failed && !s->reader && !s->audio && !s->video &&
                   !s->held && !s->pending && !s->locked;
    wl_close(s);
    return released;
}

int main(int argc, char **argv) {
    if (argc != 2) return 1;
    @autoreleasepool {
        double value;
        if (seconds((CMTime){1, 0, 1, 0}, &value) || seconds((CMTime){1, 1, 0, 0}, &value) ||
                seconds((CMTime){1, 1, 17, 0}, &value) || seconds((CMTime){1, 1, 1, 2}, &value)) return 2;
        if (!check_pull(argv[1], 1) || !check_pull(argv[1], 0) || throws != 2) return 3;
        WLReader *s = calloc(1, sizeof *s);
        if (!s) return 4;
        s->reader = (AVAssetReader *)[FailingCancel alloc];
        wl_close(s);
        if (cancels != 1) return 5;
    }
    return 0;
}
