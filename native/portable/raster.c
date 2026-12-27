/* Portable Godot 4.7 binding for the same pinned pixel and data kernels.
 * No file I/O, movie writer, or process globals beyond the Godot ABI.
 * Use Godot's allocator for scratch space and the compiler's C intrinsics
 * so the mobile binaries need no third-party runtime or SDK headers. */
#include "gdextension_interface.h"
_Static_assert(sizeof(uintptr_t)==8, "WinglessRaster requires the 64-bit Godot ABI");
#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error "WinglessRaster needs little-endian pixel and sample storage"
#endif

#define memcpy __builtin_memcpy
#define memset __builtin_memset
#define memcmp __builtin_memcmp
#define ceil __builtin_ceil
#define floor __builtin_floor
#define round __builtin_round
#include "raster_common.inc"

static GDExtensionInterfaceMemAlloc2 alloc_bytes;
static GDExtensionInterfaceMemFree2 free_bytes;
static void *scratch(size_t size,int clear) {
    void *p=alloc_bytes(size,0);
    if(p && clear) memset(p,0,size);
    return p;
}
/* Adapt the allocation sites in the verified Windows kernels. */
#define HEAP_ZERO_MEMORY 1
#define HeapAlloc(heap,flags,bytes) scratch(bytes,flags)
#define HeapFree(heap,flags,ptr) free_bytes(ptr,0)
#include "wave.inc"
#include "pose.inc"
#include "blend.inc"
#include "filters.inc"
#include "scale.inc"
#include "compose.inc"
#include "grid.inc"
#include "seal.inc"
#include "pieces.inc"

static GDExtensionVariantFromTypeConstructorFunc pack_string;
extern void wingless_sha256(const uint8_t *data,size_t size,char hex[65]);

typedef void Digest(const uint8_t *,size_t,char *);
static Digest *digest=wingless_sha256;
#if defined(__x86_64__)
#include <cpuid.h>
extern Digest wingless_sha256_ni;
static int fast_digest_available(void) {
    unsigned a,b,c,d;
    if(!__get_cpuid(1,&a,&b,&c,&d) || !(c&bit_AVX) || !(c&bit_OSXSAVE)) return 0;
    /* The OS must save both the XMM and the upper YMM register state. */
    __asm__("xgetbv" : "=a"(a),"=d"(d) : "c"(0));
    if((a&6)!=6 || !__get_cpuid_count(7,0,&a,&b,&c,&d)) return 0;
    return (b&bit_AVX2) && (b&bit_SHA);
}
#elif defined(__aarch64__) && defined(__linux__)
/* Linux and Android expose optional AArch64 CPU features through the
 * process auxiliary vector. Old loaders can leave this symbol unresolved. */
extern unsigned long getauxval(unsigned long) __attribute__((weak));
extern Digest wingless_sha256_arm;
#endif

static void checksum_call(void *user,GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args,GDExtensionInt n,
        GDExtensionVariantPtr result,GDExtensionCallError *error) {
    (void)user; (void)instance;
    error->error=GDEXTENSION_CALL_OK;
    if(n!=1 || get_type(args[0])!=BYTE_ARRAY) return;
    void *packet=byte_ptr((void*)args[0]);
    int64_t size=0;
    byte_size(packet,NULL,&size,0);
    if(size<1 || size>128*1024*1024) return;
    const uint8_t *data=bytes_read(packet,0);
    if(!data) return;
    char hex[65];
    digest(data,(size_t)size,hex);
    uintptr_t encoded=0;
    new_string(&encoded,hex);
    destroy(result);
    pack_string(result,&encoded);
    destroy_fn(STRING)(&encoded);
}

#if defined(__ANDROID__)
/* Godot 4.7.2 routes /proc/meminfo through the scoped file backend.
 * Query the same MemFree metric directly. Never grant swap or page-cache
 * credit to speculative reads. The freestanding build has no NDK sysroot.
 * This is the Linux UAPI sysinfo layout for both supported 64-bit ABIs. */
struct wingless_sysinfo {
    int64_t uptime;
    uint64_t loads[3], totalram, freeram, sharedram, bufferram, totalswap, freeswap;
    uint16_t procs, pad;
    uint64_t totalhigh, freehigh;
    uint32_t mem_unit;
};
_Static_assert(sizeof(struct wingless_sysinfo)==112 &&
               __builtin_offsetof(struct wingless_sysinfo,freeram)==40 &&
               __builtin_offsetof(struct wingless_sysinfo,mem_unit)==104, "unexpected sysinfo ABI");
extern int sysinfo(struct wingless_sysinfo *) __attribute__((weak));
static GDExtensionVariantFromTypeConstructorFunc pack_integer;

static void memory_budget_call(void *user,GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args,GDExtensionInt n,
        GDExtensionVariantPtr result,GDExtensionCallError *error) {
    (void)user; (void)instance; (void)args;
    error->error=GDEXTENSION_CALL_OK;
    struct wingless_sysinfo info={0};
    int64_t budget=-1;
    if(n==0 && sysinfo && sysinfo(&info)==0 && info.totalram && info.mem_unit &&
            info.freeram<=info.totalram && info.freeram<=(uint64_t)INT64_MAX/info.mem_unit) {
        budget=(int64_t)(info.freeram*info.mem_unit);
    }
    destroy(result);
    pack_integer(result,&budget);
}
#endif

static void unused_free(void *user,GDExtensionClassInstancePtr instance) {
    (void)user; (void)instance;
}

static void init(void *user,GDExtensionInitializationLevel level) {
    (void)user;
    if(level!=GDEXTENSION_INITIALIZATION_SCENE) return;
    uintptr_t key=0;
    new_name(&key,"size",0);
    byte_size=get_method(BYTE_ARRAY,&key,3173160232LL);
    number_size=get_method(NUMBERS,&key,3173160232LL);
    destroy_fn(NAME)(&key);
    new_name(&key,"resize",0);
    byte_resize=get_method(BYTE_ARRAY,&key,848867239LL);
    destroy_fn(NAME)(&key);
    byte_ptr=get_inside(BYTE_ARRAY);
    number_ptr=get_inside(NUMBERS);
    /* Publish only a fully usable class. Absence selects the existing
     * GDScript fallback for the entire call graph. */
    if(!byte_size || !number_size || !byte_ptr || !number_ptr || !byte_resize || !tree_setup()) return;
#if defined(__x86_64__)
    if(fast_digest_available()) digest=wingless_sha256_ni;
#elif defined(__aarch64__) && defined(__linux__)
    enum { AT_HWCAP=16, HWCAP_SHA2=1u<<6 };
    if(getauxval && (getauxval(AT_HWCAP)&HWCAP_SHA2)) digest=wingless_sha256_arm;
#endif
    for(int i=0;i<256;++i) rgba_channel[i]=(float)i/255.0f;
    uintptr_t base=0,empty=0,text=0;
    new_name(&raster_name,"WinglessRaster",0);
    new_name(&base,"RefCounted",0);
    new_name(&empty,"",0);
    new_string(&text,"");
    GDExtensionClassCreationInfo6 config={0};
    config.is_abstract=1;
    config.is_exposed=1;
    config.free_instance_func=unused_free;
    register_class(library,&raster_name,&base,&config);
    static const struct {
        const char *name;
        GDExtensionClassMethodCall call;
        GDExtensionVariantType type;
    } methods[]={
        {"apply_mask",raster_call,BYTE_ARRAY},
        {"sha256_bytes",checksum_call,STRING},
        {"restore_wave",wave_call,BYTE_ARRAY},
        {"opaque_page_over",blend_call,BYTE_ARRAY},
        {"bitmap_filter",filter_call,BYTE_ARRAY},
        {"scale_rgba",scale_call,BYTE_ARRAY},
        {"compose_portrait",compose_call,BYTE_ARRAY},
        {"source_grid",grid_call,BYTE_ARRAY},
        {"portrait_points",pose_call,BYTE_ARRAY},
        {"map_portrait",map_pose_call,BYTE_ARRAY},
        {"compose_layers",pieces_call,BYTE_ARRAY},
        {"seal_tree",seal_call,GDEXTENSION_VARIANT_TYPE_BOOL},
#if defined(__ANDROID__)
        {"memory_budget",memory_budget_call,GDEXTENSION_VARIANT_TYPE_INT},
#endif
    };
    for(size_t i=0;i<sizeof methods/sizeof *methods;++i) {
        new_name(&key,methods[i].name,0);
        GDExtensionPropertyInfo retval={methods[i].type,&empty,&empty,0,&text,6};
        GDExtensionClassMethodInfo method={0};
        method.name=&key;
        method.call_func=methods[i].call;
        method.method_flags=GDEXTENSION_METHOD_FLAG_NORMAL|GDEXTENSION_METHOD_FLAG_STATIC|GDEXTENSION_METHOD_FLAG_VARARG;
        method.has_return_value=1;
        method.return_value_info=&retval;
        register_method(library,&raster_name,&method);
        destroy_fn(NAME)(&key);
    }
    registered=1;
    destroy_fn(NAME)(&base);
    destroy_fn(NAME)(&empty);
    destroy_fn(STRING)(&text);
}

static void done(void *user,GDExtensionInitializationLevel level) {
    (void)user;
    if(level==GDEXTENSION_INITIALIZATION_SCENE && registered) {
        unregister_class(library,&raster_name);
        destroy_fn(NAME)(&raster_name);
        registered=0;
    }
}

__attribute__((visibility("default")))
GDExtensionBool wingless_raster_init(GDExtensionInterfaceGetProcAddress proc,
        GDExtensionClassLibraryPtr lib,GDExtensionInitialization *settings) {
    library=lib;
#define GET(var,name) do { \
        GDExtensionInterfaceFunctionPtr fn=proc(#name); \
        _Static_assert(sizeof(fn)==sizeof(var),"unexpected function pointer ABI"); \
        if(!fn) return 0; \
        memcpy(&var,&fn,sizeof(var)); \
    } while(0)
    GET(alloc_bytes,mem_alloc2);
    GET(free_bytes,mem_free2);
    GET(register_class,classdb_register_extension_class6);
    GET(register_method,classdb_register_extension_class_method);
    GET(unregister_class,classdb_unregister_extension_class);
    GET(new_name,string_name_new_with_latin1_chars);
    GET(new_string,string_new_with_latin1_chars);
    GET(get_method,variant_get_ptr_builtin_method);
    GET(destroy_fn,variant_get_ptr_destructor);
    GET(get_type,variant_get_type);
    GET(get_inside,variant_get_ptr_internal_getter);
    GET(tree_begin,variant_iter_init);
    GET(tree_next,variant_iter_next);
    GET(tree_at,array_operator_index_const);
    GET(tree_value,dictionary_operator_index_const);
    GET(destroy,variant_destroy);
    GET(bytes_write,packed_byte_array_operator_index);
    GET(bytes_read,packed_byte_array_operator_index_const);
    GET(numbers_read,packed_float64_array_operator_index_const);
    GDExtensionInterfaceVariantGetPtrConstructor constructor;
    GDExtensionInterfaceGetVariantFromTypeConstructor from_type;
    GDExtensionInterfaceGetVariantToTypeConstructor to_type;
    GET(constructor,variant_get_ptr_constructor);
    GET(from_type,get_variant_from_type_constructor);
    GET(to_type,get_variant_to_type_constructor);
#undef GET
    wave_buffer=constructor(BYTE_ARRAY,0);
    unpack_bytes=to_type(BYTE_ARRAY);
    pack_bytes=from_type(BYTE_ARRAY);
    pack_string=from_type(STRING);
    tree_boolean=from_type(GDEXTENSION_VARIANT_TYPE_BOOL);
#if defined(__ANDROID__)
    pack_integer=from_type(GDEXTENSION_VARIANT_TYPE_INT);
    if(!pack_integer) return 0;
#endif
    if(!wave_buffer || !unpack_bytes || !pack_bytes || !pack_string || !tree_boolean) return 0;
    settings->minimum_initialization_level=GDEXTENSION_INITIALIZATION_SCENE;
    settings->initialize=init;
    settings->deinitialize=done;
    settings->userdata=NULL;
    return 1;
}
