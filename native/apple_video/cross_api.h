#pragma once
/* Public Objective-C selectors and C ABI used by reader.m on 64-bit Apple
 * targets. Only the cross build needs these declarations. Xcode compiles the
 * same implementation against the official SDK headers instead. */
#if !defined(__APPLE__) || !defined(__LP64__)
#error "Only 64-bit Apple targets are supported."
#endif
#if __OBJC_BOOL_IS_BOOL
typedef _Bool BOOL;
#else
typedef signed char BOOL;
#endif
#define nil ((id)0)
typedef struct { int64_t value; int32_t timescale; uint32_t flags; int64_t epoch; } CMTime;
typedef struct { CMTime start, duration; } CMTimeRange;
typedef struct { double a, b, c, d, tx, ty; } CGAffineTransform;
typedef struct WLSample *CMSampleBufferRef;
typedef struct WLBlock *CMBlockBufferRef;
typedef struct WLBuffer *CVPixelBufferRef;
enum { kCVPixelFormatType_32BGRA=0x42475241, kAudioFormatLinearPCM=0x6c70636d,
       kCVPixelBufferLock_ReadOnly=1, AVAssetReaderStatusReading=1, AVAssetReaderStatusCompleted=2,
       kCMTimeFlags_Valid=1, kCMTimeFlags_ImpliedValueFlagsMask=28 };
extern void *calloc(size_t, size_t);
extern void free(void *);
extern void CFRelease(const void *);
extern double CMTimeGetSeconds(CMTime);
extern CMTime CMTimeMakeWithSeconds(double, int32_t);
extern CMTime CMSampleBufferGetPresentationTimeStamp(CMSampleBufferRef);
extern CVPixelBufferRef CMSampleBufferGetImageBuffer(CMSampleBufferRef);
extern CMBlockBufferRef CMSampleBufferGetDataBuffer(CMSampleBufferRef);
extern long CMSampleBufferGetNumSamples(CMSampleBufferRef);
extern size_t CMBlockBufferGetDataLength(CMBlockBufferRef);
extern int32_t CMBlockBufferCopyDataBytes(CMBlockBufferRef, size_t, size_t, void *);
extern const void *const kCVPixelBufferPixelFormatTypeKey;
extern uint32_t CVPixelBufferGetPixelFormatType(CVPixelBufferRef);
extern size_t CVPixelBufferGetWidth(CVPixelBufferRef);
extern size_t CVPixelBufferGetHeight(CVPixelBufferRef);
extern size_t CVPixelBufferGetBytesPerRow(CVPixelBufferRef);
extern void *CVPixelBufferGetBaseAddress(CVPixelBufferRef);
extern int32_t CVPixelBufferLockBaseAddress(CVPixelBufferRef, uint64_t);
extern int32_t CVPixelBufferUnlockBaseAddress(CVPixelBufferRef, uint64_t);

__attribute__((objc_root_class))
@interface NSObject
+ (instancetype)alloc;
@end
@interface NSString : NSObject
+ (instancetype)stringWithUTF8String:(const char *)value;
@end
@interface NSURL : NSObject
+ (instancetype)fileURLWithPath:(NSString *)path;
@end
@interface NSNumber : NSObject
+ (NSNumber *)numberWithInt:(int)value;
+ (NSNumber *)numberWithBool:(BOOL)value;
@end
@interface NSDictionary : NSObject
+ (instancetype)dictionaryWithObjects:(const id [])objects forKeys:(const id [])keys count:(unsigned long)n;
@end
@interface NSArray : NSObject
+ (instancetype)arrayWithObjects:(const id [])objects count:(unsigned long)n;
- (id)firstObject;
@end
extern NSString *const AVMediaTypeAudio, *const AVMediaTypeVideo;
extern NSString *const AVFormatIDKey, *const AVSampleRateKey, *const AVNumberOfChannelsKey;
extern NSString *const AVLinearPCMIsFloatKey, *const AVLinearPCMBitDepthKey;
extern NSString *const AVLinearPCMIsBigEndianKey, *const AVLinearPCMIsNonInterleaved;
@interface AVURLAsset : NSObject
+ (instancetype)URLAssetWithURL:(NSURL *)url options:(NSDictionary *)options;
- (NSArray *)tracksWithMediaType:(NSString *)type;
- (CMTime)duration;
@end
@interface AVAssetTrack : NSObject
- (CGAffineTransform)preferredTransform;
@end
@interface AVAssetReaderOutput : NSObject
- (CMSampleBufferRef)copyNextSampleBuffer;
- (void)setAlwaysCopiesSampleData:(BOOL)value;
@end
@interface AVAssetReaderTrackOutput : AVAssetReaderOutput
- (instancetype)initWithTrack:(AVAssetTrack *)track outputSettings:(NSDictionary *)settings;
@end
@interface AVAssetReaderAudioMixOutput : AVAssetReaderOutput
- (instancetype)initWithAudioTracks:(NSArray *)tracks audioSettings:(NSDictionary *)settings;
@end
@interface AVAssetReader : NSObject
- (instancetype)initWithAsset:(AVURLAsset *)asset error:(void *)error;
- (void)setTimeRange:(CMTimeRange)range;
- (BOOL)canAddOutput:(AVAssetReaderOutput *)output;
- (void)addOutput:(AVAssetReaderOutput *)output;
- (BOOL)startReading;
- (long)status;
- (void)cancelReading;
@end
