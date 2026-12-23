/* Loaded for a private, managed J1 take only. Hand the exact pixels and
 * signed interleaved mix to the owning local process. No persistent server,
 * command execution, network access, filename from a job or frame drops. */
#include <tmmintrin.h>
#include <cpuid.h>

static GDExtensionInterfaceClassdbConstructObject3 movie_construct;
static GDExtensionInterfaceObjectSetInstance movie_attach;
static GDExtensionInterfaceClassdbGetMethodBind movie_method;
static GDExtensionInterfaceObjectMethodBindPtrcall movie_call;
static GDExtensionInterfaceObjectDestroy movie_destroy;
static GDExtensionInterfaceRefGetObject movie_ref;
static GDExtensionInterfaceStringToUtf8Chars movie_utf8;
static GDExtensionInterfacePrintError movie_error;
static GDExtensionMethodBindPtr movie_add, image_get_data, image_get_format, notify_instance;
static uintptr_t writer_name, writer_base;
static GDExtensionObjectPtr singleton;
static int movie_registered;
static HANDLE stream=INVALID_HANDLE_VALUE;
static HANDLE video_out=INVALID_HANDLE_VALUE;
static BCRYPT_HASH_HANDLE frames_hash=NULL,pcm_hash=NULL;
static uint8_t *rgb=NULL;
static int shuffled;
static int protocol=2;
static uint32_t frames;
static int armed;
static int dead;
/* When the OP ends on the same tick as a new scene, the following
 * disappearance poll is a frame late. Preserve one prior image by value
 * (Godot packed-array COW) and its stereo tick. Neither is encoded. */
static int observing_exit,carry_ready,echo_first;
static uintptr_t carry[4];
static uint8_t carry_pcm[6400];
static uint32_t carry_shape[4];
static void forget_frame(void) {
    if (carry_ready) destroy_fn(BYTE_ARRAY)(carry);
    memset(carry,0,sizeof(carry));
    carry_ready=0;
}
static char endpoint[96];
static const char *method_names[]={"_get_audio_mix_rate","_get_audio_speaker_mode",
    "_handles_file","_write_begin","_write_frame","_write_end"};
static uintptr_t writer_ids[6];

static int recording_requested(void) {
    char mode[36]={0},token[36]={0};
    if (GetEnvironmentVariableA("WINGLESS_CAPTURE_MANAGED",mode,sizeof mode)!=1 || mode[0]!='1' ||
        GetEnvironmentVariableA("WINGLESS_CAPTURE_VERSION",mode,sizeof mode)!=8 || strcmp(mode,"20261222") ||
        GetEnvironmentVariableA("WINGLESS_MOVIE_STREAM",token,sizeof token)!=32 ||
        strspn(token,"0123456789abcdef")!=32) return 0;
    const char prefix[]="\\\\.\\pipe\\WinglessMovie-";
    memcpy(endpoint,prefix,sizeof prefix-1);
    memcpy(endpoint+sizeof prefix-1,token,33);
    return 1;
}
static void close_output(void) {
    forget_frame();
    observing_exit=echo_first=0;
    if (video_out!=INVALID_HANDLE_VALUE) { CloseHandle(video_out); video_out=INVALID_HANDLE_VALUE; }
    if (frames_hash) { BCryptDestroyHash(frames_hash); frames_hash=NULL; }
    if (pcm_hash) { BCryptDestroyHash(pcm_hash); pcm_hash=NULL; }
    if (rgb) { HeapFree(GetProcessHeap(),0,rgb); rgb=NULL; }
    if (stream!=INVALID_HANDLE_VALUE) {
        CloseHandle(stream);
        stream=INVALID_HANDLE_VALUE;
    }
}
static void failed(const char *why) {
    if (!dead) movie_error(why,"WinglessMovie","movie.inc",__LINE__,0);
    dead=1;
    close_output();
}
static int write_to(HANDLE handle,const void *bytes,DWORD count) {
    while (count && !dead && handle!=INVALID_HANDLE_VALUE) {
        DWORD sent=0;
        if (!WriteFile(handle,bytes,count,&sent,NULL) || sent==0) break;
        bytes=(const uint8_t *)bytes+sent;
        count-=sent;
    }
    if (count) failed("J1 stream receiver disconnected.");
    return count==0;
}
static int send_block(const void *bytes,DWORD count){return write_to(stream,bytes,count);}
/* The master stores RGB. For RGBA8 remove alpha without any matrix, gamma,
 * scaling or chroma conversion. All 4-byte reads and 16-byte writes are in
 * bounds, including the final group (the private allocation has padding). */
#define FRAME_PIXELS (1440*1080)
__attribute__((target("ssse3")))
static void shuffle_rgb24(uint8_t *dst,const uint8_t *src) {
    const __m128i mask=_mm_setr_epi8(0,1,2,4,5,6,8,9,10,12,13,14,-1,-1,-1,-1);
    for(int i=0;i<FRAME_PIXELS;i+=4) {
        __m128i input=_mm_loadu_si128((const __m128i *)(src+4*i));
        _mm_storeu_si128((__m128i *)(dst+3*i),_mm_shuffle_epi8(input,mask));
    }
}
static void strip_alpha(uint8_t *dst,const uint8_t *src){
    if(shuffled)shuffle_rgb24(dst,src);
    else for(int i=0;i<FRAME_PIXELS;i++)memcpy(dst+3*i,src+4*i,3);
}
static int open_video(void){
    char mode[8]={0};
    protocol=2;
    if(GetEnvironmentVariableA("WINGLESS_CAPTURE_CHANNELS",mode,sizeof mode)!=1)return 1;
    if(mode[0]!='3' && mode[0]!='4')return 0;
    protocol=mode[0]-'0';
    char remote[112]={0};
    memcpy(remote,endpoint,strlen(endpoint));
    memcpy(remote+strlen(endpoint),".rgb",5);
    video_out=CreateFileA(remote,GENERIC_WRITE,0,NULL,OPEN_EXISTING,
                         FILE_ATTRIBUTE_NORMAL|SECURITY_SQOS_PRESENT|SECURITY_IDENTIFICATION,NULL);
    ULONG a=0,b=0;
    if(video_out==INVALID_HANDLE_VALUE || !GetNamedPipeServerProcessId(video_out,&a) ||
       !GetNamedPipeServerProcessId(stream,&b) || !a || a!=b)return 0;
    rgb=HeapAlloc(GetProcessHeap(),0,FRAME_PIXELS*3+16);
    if(!rgb)return 0;
    unsigned int eax,ebx,ecx,edx;
    shuffled=__get_cpuid(1,&eax,&ebx,&ecx,&edx) && (ecx&bit_SSSE3);
    if(protocol==4 && (!sha_provider ||
       !BCRYPT_SUCCESS(BCryptCreateHash(sha_provider,&frames_hash,NULL,0,NULL,0,0)) ||
       !BCRYPT_SUCCESS(BCryptCreateHash(sha_provider,&pcm_hash,NULL,0,NULL,0,0))))return 0;
    return 1;
}
static GDExtensionMethodBindPtr binding(const char *parent, const char *method, int64_t hash) {
    uintptr_t cn=0,fn=0;
    new_name(&cn,parent,0);
    new_name(&fn,method,0);
    GDExtensionMethodBindPtr mb=movie_method(&cn,&fn,hash);
    destroy_fn(NAME)(&fn);
    destroy_fn(NAME)(&cn);
    return mb;
}
#define VIRTUAL_METHOD(function) static void function(GDExtensionClassInstancePtr self, \
        const GDExtensionConstTypePtr *args, GDExtensionTypePtr result)
VIRTUAL_METHOD(mix_rate) {
    (void)self; (void)args;
    *(int64_t *)result=48000;
}
VIRTUAL_METHOD(stereo) {
    (void)self; (void)args;
    *(int64_t *)result=0;
}
VIRTUAL_METHOD(accept_path) {
    (void)self;
    char path[2049]={0};
    int64_t len=movie_utf8(args[0],path,2048);
    *(GDExtensionBool *)result=(len>=10 && len<=2048 && !memcmp(path+len-10,"record.wfr",10));
}
VIRTUAL_METHOD(begin_capture) {
    (void)self;
    const int32_t *wh=(const int32_t *)args[0];
    int64_t fps=*(const int64_t *)args[1];
    *(int64_t *)result=1;
    if (stream!=INVALID_HANDLE_VALUE || fps!=60 || wh[0]!=1440 || wh[1]!=1080) {
        failed("Expected a single 1440 x 1080, 60 fps capture.");
        return;
    }
    stream=CreateFileA(endpoint,GENERIC_WRITE,0,NULL,OPEN_EXISTING,
                      FILE_ATTRIBUTE_NORMAL|SECURITY_SQOS_PRESENT|SECURITY_IDENTIFICATION,NULL);
    if (stream==INVALID_HANDLE_VALUE) { failed("Could not reach the local J1 receiver."); return; }
    if(!open_video()){failed("Could not open the assigned video channel.");return;}
    uint32_t header[]={0x314f4657,(uint32_t)protocol,GetCurrentProcessId(),1440,1080,60,48000,2,800};
    frames=0;
    armed=0;
    if (send_block(header,sizeof header)) *(int64_t *)result=0;
}
VIRTUAL_METHOD(write_capture) {
    (void)self;
    *(int64_t *)result=1;
    if (stream==INVALID_HANDLE_VALUE || dead) return;
    /* Keep the engine's movie clock, omit only pre-title / pre-entry frames.
     * The first transmitted absolute frame is audited against the scene cut. */
    if (!armed) {
        if(observing_exit){
            GDExtensionObjectPtr last=movie_ref(args[0]);
            const void *previous=*(const void *const *)args[1];
            int64_t form=0, total=0;
            if(!last || !previous){failed("Missing transition surface."); return;}
            movie_call(image_get_format,last,NULL,&form);
            forget_frame();
            movie_call(image_get_data,last,NULL,carry);
            carry_ready=1;
            byte_size(carry,NULL,&total,0);
            if((form!=4 && form!=5) || total!=FRAME_PIXELS*(form-1)){
                failed("Unexpected transition surface.");return;
            }
            carry_shape[0]=frames;
            carry_shape[1]=(uint32_t)total;
            carry_shape[2]=(uint32_t)form+10;
            carry_shape[3]=sizeof(carry_pcm);
            memcpy(carry_pcm,previous,sizeof(carry_pcm));
        }
        ++frames;
        *(int64_t *)result=0;
        return;
    }
    GDExtensionObjectPtr image=movie_ref(args[0]);
    const void *pcm=*(const void *const *)args[1];
    if (!image || !pcm) { failed("Null recording surface or audio."); return; }
    int64_t format=0,count=0;
    movie_call(image_get_format,image,NULL,&format);
    if (format!=4 && format!=5) { failed("Unsupported recording surface format."); return; }
    uintptr_t packed[2]={0,0};
    movie_call(image_get_data,image,NULL,packed);
    byte_size(packed,NULL,&count,0);
    if (count!=1440*1080*(format==4 ? 3 : 4)) {
        failed("Unexpected recording surface size.");
    } else {
        const uint8_t *pixels=bytes_read(packed,0);
        if(!pixels){failed("No pixels on the recording surface.");}
        else {
        if(protocol>=3 && format==5){
            strip_alpha(rgb,pixels);
            pixels=rgb;count=FRAME_PIXELS*3;format=4;
        }
        uint32_t header[]={frames,(uint32_t)count,(uint32_t)format,800*2*4};
        if(echo_first){
            uint32_t proof[]={frames,(uint32_t)count,(uint32_t)format+20,800*2*4};
            echo_first=0;
            if(!send_block(proof,sizeof proof) || !send_block(pixels,(DWORD)count) || !send_block(pcm,800*2*4)){
                destroy_fn(BYTE_ARRAY)(packed);return;
            }
        }
        if (protocol==4 && (!BCRYPT_SUCCESS(BCryptHashData(frames_hash,(PUCHAR)pixels,(ULONG)count,0)) ||
                              !BCRYPT_SUCCESS(BCryptHashData(pcm_hash,(PUCHAR)pcm,800*2*4,0)))) {
            failed("Could not measure the source recording.");
        } else if (send_block(header,sizeof header) &&
                write_to(protocol>=3 ? video_out : stream,pixels,(DWORD)count) && send_block(pcm,800*2*4)) {
            ++frames;
            *(int64_t *)result=0;
        }
        }
    }
    destroy_fn(BYTE_ARRAY)(packed);
}
VIRTUAL_METHOD(end_capture) {
    (void)self; (void)args; (void)result;
    if (stream!=INVALID_HANDLE_VALUE) {
        uint32_t trailer[]={frames,0,0,0};
        if (protocol==4){
            uint8_t proof[64];
            if (!BCRYPT_SUCCESS(BCryptFinishHash(frames_hash,proof,32,0)) ||
                !BCRYPT_SUCCESS(BCryptFinishHash(pcm_hash,proof+32,32,0))) {
                failed("No source proof at end of capture.");
            } else if (send_block(trailer,sizeof trailer))send_block(proof,sizeof proof);
        } else send_block(trailer,sizeof trailer);
        close_output();
    }
}
#undef VIRTUAL_METHOD

static void arm_movie(void *user,GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args,GDExtensionInt n,
        GDExtensionVariantPtr result,GDExtensionCallError *error) {
    (void)user; (void)instance; (void)args; (void)result;
    error->error=GDEXTENSION_CALL_OK;
    if(stream==INVALID_HANDLE_VALUE || dead || armed)return;
    if(n==1){observing_exit=1;return;}
    if(n==2){observing_exit=0;forget_frame();return;}
    if(n!=0)return;
    if(carry_ready){
        const uint8_t *prior=bytes_read(carry,0);
        if(!prior || carry_shape[0]+1!=frames || !send_block(carry_shape,sizeof carry_shape) ||
           !send_block(prior,carry_shape[1]) || !send_block(carry_pcm,sizeof(carry_pcm))){
            failed("Could not send the transition sample.");return;
        }
        echo_first=1;
        forget_frame();
    }
    observing_exit=0;
    armed=1;
}

static GDExtensionClassCallVirtual movie_virtual(void *ctx, GDExtensionConstStringNamePtr n, uint32_t hash) {
    (void)ctx;
    static const uint32_t expected[]={3905245786U,2549190337U,3927539163U,1866453460U,2784607037U,3218959716U};
    static const GDExtensionClassCallVirtual fns[]={mix_rate,stereo,accept_path,begin_capture,write_capture,end_capture};
    for (int j=0;j<6;j++) if (writer_ids[j]==*(const uintptr_t *)n && expected[j]==hash) return fns[j];
    return NULL;
}
static void free_writer(void *unused,GDExtensionClassInstancePtr inst) {
    (void)unused;
    if (inst==singleton) { singleton=NULL; close_output(); }
}
static GDExtensionObjectPtr new_writer(void *unused,GDExtensionBool post) {
    (void)unused;
    if (singleton) return NULL;
    GDExtensionObjectPtr obj=movie_construct(&writer_base);
    if (!obj) return NULL;
    movie_attach(obj,&writer_name,obj);
    if (post) {
        int64_t what=0;
        GDExtensionBool reversed=0;
        const void *args[]={&what,&reversed};
        movie_call(notify_instance,obj,args,NULL);
    }
    return obj;
}
static void movie_startup(void) {
    if (!recording_requested()) return;
    notify_instance=binding("Object","notification",4023243586LL);
    movie_add=binding("MovieWriter","add_writer",4023702871LL);
    image_get_data=binding("Image","get_data",2362200018LL);
    image_get_format=binding("Image","get_format",3847873762LL);
    if (!notify_instance || !movie_add || !image_get_data || !image_get_format) return;
    new_name(&writer_name,"WinglessMovie",0);
    new_name(&writer_base,"MovieWriter",0);
    for (int i=0;i<6;i++) new_name(&writer_ids[i],method_names[i],0);
    GDExtensionClassCreationInfo6 config={0};
    config.is_exposed=1;
    config.create_instance_func=new_writer;
    config.free_instance_func=free_writer;
    config.get_virtual_func=movie_virtual;
    register_class(library,&writer_name,&writer_base,&config);
    movie_registered=1;
    singleton=new_writer(NULL,1);
    if (!singleton) { failed("Could not initialize the J1 writer."); return; }
    const void *args[]={&singleton};
    movie_call(movie_add,NULL,args,NULL);
}
static void movie_shutdown(void) {
    if (!movie_registered) return;
    close_output();
    if (singleton) movie_destroy(singleton);
    unregister_class(library,&writer_name);
    for(int i=0;i<6;i++) destroy_fn(NAME)(&writer_ids[i]);
    destroy_fn(NAME)(&writer_name);
    destroy_fn(NAME)(&writer_base);
    movie_registered=0;
}
