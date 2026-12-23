/*
 * Wingless raster accelerator, for the bundled Godot 4.7.2 x86-64 ABI.
 * The compositor is stateless. The separately gated recording writer
 * communicates only with the local receiver for an assigned take.
 */
#include "gdextension_interface.h"
#include <stdint.h>
#include <stddef.h>
#include <math.h>
#include <string.h>
#define BYTE_ARRAY GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY
#define NUMBERS GDEXTENSION_VARIANT_TYPE_PACKED_FLOAT64_ARRAY
#define NAME GDEXTENSION_VARIANT_TYPE_STRING_NAME
#define STRING GDEXTENSION_VARIANT_TYPE_STRING

static GDExtensionClassLibraryPtr library;
static GDExtensionInterfaceStringNameNewWithLatin1Chars new_name;
static GDExtensionInterfaceStringNewWithLatin1Chars new_string;
static GDExtensionInterfaceClassdbRegisterExtensionClass6 register_class;
static GDExtensionInterfaceClassdbRegisterExtensionClassMethod register_method;
static GDExtensionInterfaceClassdbUnregisterExtensionClass unregister_class;
static GDExtensionInterfaceVariantGetPtrBuiltinMethod get_method;
static GDExtensionInterfaceVariantGetPtrDestructor destroy_fn;
static GDExtensionInterfaceVariantGetType get_type;
static GDExtensionVariantFromTypeConstructorFunc pack_bytes;
static GDExtensionTypeFromVariantConstructorFunc unpack_bytes;
static GDExtensionInterfaceVariantDestroy destroy;
static GDExtensionInterfacePackedByteArrayOperatorIndex bytes_write;
static GDExtensionInterfacePackedByteArrayOperatorIndexConst bytes_read;
static GDExtensionInterfacePackedFloat64ArrayOperatorIndexConst numbers_read;
static GDExtensionInterfaceGetVariantGetInternalPtrFunc get_inside;
static GDExtensionVariantGetInternalPtrFunc byte_ptr, number_ptr;
static GDExtensionPtrBuiltInMethod byte_size, number_size, byte_resize;
static uintptr_t raster_name;
static int registered;

static inline double lower(double a, double b) { return a < b ? a : b; }
static inline double upper(double a, double b) { return a > b ? a : b; }
static inline double smooth(double x) {
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    return x*x*(3.0 - 2.0*x);
}
static inline uint8_t weight(uint8_t a, double k) {
    return (uint8_t)(a*k+0.5);
}
static float rgba_channel[256];

/* Same straight-alpha color space as Godot 4.7 Color::blend. Skip zero
 * coverage like Image::blend_rect (including RGB hidden behind alpha).
 * Cache the underlay coverage for all four channels, and preserve the
 * original silhouette for keep-alpha donors. */
static inline uint8_t encode_channel(float value) {
    if (value>=1.0f) return 255;
    return (uint8_t)(value*255.0f);
}
static void merge_portrait(uint8_t *top,const uint8_t *base,int bytes,int keep) {
    for(int i=0;i<bytes;i+=4){
        const uint8_t *old=base+i;
        uint8_t *fresh=top+i;
        const unsigned a=fresh[3];
        if(!a){memcpy(fresh,old,4);continue;}
        if(a!=255){
            const float coverage=rgba_channel[a], behind=1.0f-coverage;
            const float mask=rgba_channel[old[3]];
            const float opacity=mask*behind+coverage;
            for(int j=0;j<3;j++){
                float back=rgba_channel[old[j]]*mask*behind;
                float front=rgba_channel[fresh[j]]*coverage;
                fresh[j]=encode_channel((back+front)/opacity);
            }
            if(!keep)fresh[3]=encode_channel(opacity);
        }
        if(keep)fresh[3]=old[3];
    }
}

/* Format: operation, width, height, solid, left/top/right/bottom, scale XY,
 * then clipped protection windows (lo,hi,interior bounds and center bounds).
 * All coordinates are computed by Godot at the same precision as the fallback.
 */
static int valid(const double *v, int64_t n, int64_t count) {
    if (n<10 || n>10+128*12 || (n-10)%12 || count<=0) return 0;
    for (int i=0; i<n; ++i)
        if (!(v[i]>-1000000 && v[i]<1000000)) return 0;
    int w=(int)v[1], h=(int)v[2];
    if (w<1 || h<1 || w>2048 || h>2048 || count!=w*h*4 || w!=v[1] || h!=v[2]) return 0;
    if (v[0]==1) return n==10;
    if ((v[0]!=0 && v[0]!=2 && v[0]!=3) || v[8]<=0 || v[9]<=0) return 0;
    if (v[4]!=0 && (v[4]<=0 || v[5]<=0 || v[6]<=0 || v[7]<=0)) return 0;
    for (int i=10; i<n; i+=12) {
        if (v[i]<0 || v[i+1]<0 || v[i+2]>w || v[i+3]>h ||
            v[i]>v[i+2] || v[i+1]>v[i+3]) return 0;
    }
    return 1;
}

static void alpha_strip(uint8_t *out, const uint8_t *original, const double *v, int n,int first,int stop) {
    const int w=(int)v[1], h=(int)v[2], size=w*(stop-first)*4;
    if (v[0]==1) {
        for (int i=3; i<size; i+=4) out[i]=original[i];
        return;
    }
    if (v[3]!=0) {
        for (int i=3; i<size; i+=4) {
            unsigned a=original[i]<out[i]?original[i]:out[i];
            if (a<=241) out[i]=0;
            else if (a<255) out[i]=weight(out[i],smooth(((double)a-241.0)/14.0));
        }
    }
    if (v[4]>0) {
        double curve[2048];
        for (int x=0; x<w; ++x)
            curve[x]=smooth(lower((x+0.5)/v[4],(w-x-0.5)/v[6]));
        const int side=(int)ceil(v[4]), end=w-(int)ceil(v[6]);
        for (int y=first; y<stop; ++y) {
            const double vy=smooth(lower((y+0.5)/v[5],(h-y-0.5)/v[7]));
            uint8_t *line=out+(y-first)*w*4;
            for (int x=0; x<w; ++x) {
                if (vy>=1 && x==side && end>side) {
                    x=end-1;
                    continue;
                }
                uint8_t *a=line+x*4+3;
                if (*a) *a=weight(*a,lower(curve[x],vy));
            }
        }
    }
    for (int pos=10; pos<n; pos+=12) {
        const double *s=v+pos;
        const int y1=(int)s[3]<stop?(int)s[3]:stop, x1=(int)s[2];
        for (int y=(int)s[1]>first?(int)s[1]:first; y<y1; ++y) {
            const double dy=upper(s[5]-y-0.5,y+0.5-s[7])/v[9];
            for (int x=(int)s[0]; x<x1; ++x) {
                uint8_t *pixel=out+((y-first)*w+x)*4;
                if (x>=s[8] && x<s[10] && y>=s[9] && y<s[11]) {
                    pixel[0]=pixel[1]=pixel[2]=pixel[3]=0;
                } else {
                    const double dx=upper(s[4]-x-0.5,x+0.5-s[6])/v[8];
                    pixel[3]=weight(pixel[3],smooth(upper(dx,dy)/4.0));
                }
            }
        }
    }
}

static void raster_call(void *user, GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args, GDExtensionInt n,
        GDExtensionVariantPtr result, GDExtensionCallError *error) {
    (void)user;
    (void)instance;
    error->error=GDEXTENSION_CALL_OK;
    if (n!=3 || get_type(args[0])!=BYTE_ARRAY || get_type(args[1])!=BYTE_ARRAY || get_type(args[2])!=NUMBERS) return;
    void *top=byte_ptr((void*)args[0]);
    void *base=byte_ptr((void*)args[1]);
    void *params=number_ptr((void*)args[2]);
    int64_t size=0, bottom=0, param_count=0;
    byte_size(top,NULL,&size,0);
    byte_size(base,NULL,&bottom,0);
    number_size(params,NULL,&param_count,0);
    if (size!=bottom || size<4 || param_count<10) return;
    const double *v=numbers_read(params,0);
    if (!v || !valid(v,param_count,size)) return;
    const uint8_t *under=bytes_read(base,0);
    if (!under) return;
    /* A Variant copy shares the Array reference, so use an independently
     * constructed PackedByteArray to trigger copy-on-write before editing. */
    uint64_t buffer[4];
    unpack_bytes(buffer,(void*)args[0]);
    uint8_t *data=bytes_write(buffer,0);
    if (data) {
        alpha_strip(data,under,v,(int)param_count,0,(int)v[2]);
        if (v[0]>=2) merge_portrait(data,under,(int)size,v[0]==3);
        destroy(result);
        pack_bytes(result,buffer);
    }
    destroy_fn(BYTE_ARRAY)(buffer);
}

#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include "checksum.inc"
#include "movie.inc"
#include "wave.inc"
#include "pose.inc"
#include "blend.inc"
#include "filters.inc"
#include "scale.inc"
#include "compose.inc"
#include "grid.inc"
#include "seal.inc"
#include "pieces.inc"

/* Budget small, optional reads against both physical and commit headroom.
 * No reuse between calls: several capture processes may be growing together. */
static GDExtensionVariantFromTypeConstructorFunc pack_integer;
static void memory_budget_call(void *user,GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args,GDExtensionInt n,
        GDExtensionVariantPtr result,GDExtensionCallError *error) {
    (void)user; (void)instance; (void)args;
    error->error=GDEXTENSION_CALL_OK;
    MEMORYSTATUSEX stat={0};
    stat.dwLength=sizeof stat;
    int64_t budget=-1;
    if (n==0 && GlobalMemoryStatusEx(&stat)) {
        DWORDLONG free_bytes=stat.ullAvailPhys<stat.ullAvailPageFile?stat.ullAvailPhys:stat.ullAvailPageFile;
        if (free_bytes<=INT64_MAX) budget=(int64_t)free_bytes;
    }
    destroy(result);
    pack_integer(result,&budget);
}

static void unused_free(void *userdata, GDExtensionClassInstancePtr instance) {
    (void)userdata; (void)instance;
}
static void init(void *userdata, GDExtensionInitializationLevel level) {
    (void)userdata;
    if (level!=GDEXTENSION_INITIALIZATION_SCENE) return;
    uintptr_t size=0;
    new_name(&size,"size",0);
    byte_size=get_method(BYTE_ARRAY,&size,3173160232LL);
    number_size=get_method(NUMBERS,&size,3173160232LL);
    destroy_fn(NAME)(&size);
    new_name(&size,"resize",0);
    byte_resize=get_method(BYTE_ARRAY,&size,848867239LL);
    destroy_fn(NAME)(&size);
    byte_ptr=get_inside(BYTE_ARRAY);
    number_ptr=get_inside(NUMBERS);
    if (!byte_size || !number_size || !byte_ptr || !number_ptr) return;
    uintptr_t base=0, name=0, empty=0, text=0;
    new_name(&raster_name,"WinglessRaster",0);
    new_name(&base,"RefCounted",0);
    new_name(&name,"apply_mask",0);
    new_name(&empty,"",0);
    new_string(&text,"");
    GDExtensionClassCreationInfo6 config={0};
    config.is_abstract=1;
    config.is_exposed=1;
    config.free_instance_func=unused_free;
    register_class(library,&raster_name,&base,&config);
    GDExtensionPropertyInfo retval={BYTE_ARRAY,&empty,&empty,0,&text,6};
    GDExtensionClassMethodInfo method={0};
    method.name=&name;
    method.call_func=raster_call;
    method.method_flags=GDEXTENSION_METHOD_FLAG_NORMAL|GDEXTENSION_METHOD_FLAG_STATIC|GDEXTENSION_METHOD_FLAG_VARARG;
    method.has_return_value=1;
    method.return_value_info=&retval;
    register_method(library,&raster_name,&method);
    uintptr_t hash_name=0;
    new_name(&hash_name,"sha256_bytes",0);
    method.name=&hash_name;
    method.call_func=checksum_call;
    retval.type=STRING;
    register_method(library,&raster_name,&method);
    destroy_fn(NAME)(&hash_name);
    new_name(&hash_name,"restore_wave",0);
    method.name=&hash_name;
    method.call_func=wave_call;
    retval.type=BYTE_ARRAY;
    register_method(library,&raster_name,&method);
    destroy_fn(NAME)(&hash_name);
    for(int i=0;i<256;i++) rgba_channel[i]=(float)i/255.0f;
    new_name(&hash_name,"opaque_page_over",0);
    method.name=&hash_name;
    method.call_func=blend_call;
    register_method(library,&raster_name,&method);
    destroy_fn(NAME)(&hash_name);
    new_name(&hash_name,"bitmap_filter",0);
    method.name=&hash_name;
    method.call_func=filter_call;
    register_method(library,&raster_name,&method);
    destroy_fn(NAME)(&hash_name);
    new_name(&hash_name,"scale_rgba",0);
    method.name=&hash_name;
    method.call_func=scale_call;
    register_method(library,&raster_name,&method);
    destroy_fn(NAME)(&hash_name);
    new_name(&hash_name,"compose_portrait",0);
    method.name=&hash_name;
    method.call_func=compose_call;
    register_method(library,&raster_name,&method);
    destroy_fn(NAME)(&hash_name);
    new_name(&hash_name,"source_grid",0);
    method.name=&hash_name;
    method.call_func=grid_call;
    register_method(library,&raster_name,&method);
    destroy_fn(NAME)(&hash_name);
    new_name(&hash_name,"portrait_points",0);
    method.name=&hash_name;
    method.call_func=pose_call;
    register_method(library,&raster_name,&method);
    destroy_fn(NAME)(&hash_name);
    new_name(&hash_name,"map_portrait",0);
    method.name=&hash_name;
    method.call_func=map_pose_call;
    register_method(library,&raster_name,&method);
    destroy_fn(NAME)(&hash_name);
    if(tree_setup()){
        new_name(&hash_name,"compose_layers",0);
        method.name=&hash_name;
        method.call_func=pieces_call;
        register_method(library,&raster_name,&method);
        destroy_fn(NAME)(&hash_name);
        new_name(&hash_name,"seal_tree",0);
        method.name=&hash_name;
        method.call_func=seal_call;
        retval.type=GDEXTENSION_VARIANT_TYPE_BOOL;
        register_method(library,&raster_name,&method);
        destroy_fn(NAME)(&hash_name);
    }
    if (pack_integer) {
        new_name(&hash_name,"memory_budget",0);
        method.name=&hash_name;
        method.call_func=memory_budget_call;
        retval.type=GDEXTENSION_VARIANT_TYPE_INT;
        register_method(library,&raster_name,&method);
        destroy_fn(NAME)(&hash_name);
    }
    new_name(&hash_name,"arm_movie",0);
    method.name=&hash_name;
    method.call_func=arm_movie;
    method.has_return_value=0;
    method.return_value_info=NULL;
    register_method(library,&raster_name,&method);
    destroy_fn(NAME)(&hash_name);
    if (!BCRYPT_SUCCESS(BCryptOpenAlgorithmProvider(&sha_provider,BCRYPT_SHA256_ALGORITHM,NULL,0))) sha_provider=NULL;
    registered=1;
    destroy_fn(NAME)(&base);
    destroy_fn(NAME)(&name);
    destroy_fn(NAME)(&empty);
    destroy_fn(STRING)(&text);
    movie_startup();
}
static void done(void *userdata, GDExtensionInitializationLevel level) {
    (void)userdata;
    if (level==GDEXTENSION_INITIALIZATION_SCENE && registered) {
        movie_shutdown();
        if (sha_provider) BCryptCloseAlgorithmProvider(sha_provider,0);
        sha_provider=NULL;
        unregister_class(library,&raster_name);
        destroy_fn(NAME)(&raster_name);
        registered=0;
    }
}

__declspec(dllexport) GDExtensionBool wingless_raster_init(GDExtensionInterfaceGetProcAddress proc,
        GDExtensionClassLibraryPtr lib, GDExtensionInitialization *settings) {
    library=lib;
#define GET(var,name) do { \
        GDExtensionInterfaceFunctionPtr fn=proc(#name); \
        _Static_assert(sizeof(fn)==sizeof(var), "unexpected function pointer ABI"); \
        if(!fn) return 0; \
        __builtin_memcpy(&var,&fn,sizeof(var)); \
    } while(0)
    GET(register_class,classdb_register_extension_class6);
    GET(register_method,classdb_register_extension_class_method);
    GET(unregister_class,classdb_unregister_extension_class);
    GET(new_name,string_name_new_with_latin1_chars);
    GET(new_string,string_new_with_latin1_chars);
    GET(get_method,variant_get_ptr_builtin_method);
    GDExtensionInterfaceVariantGetPtrConstructor constructor;
    GET(constructor,variant_get_ptr_constructor);
    wave_buffer=constructor(BYTE_ARRAY,0);
    GET(destroy_fn,variant_get_ptr_destructor);
    GET(get_type,variant_get_type);
    GET(get_inside,variant_get_ptr_internal_getter);
    GET(tree_begin,variant_iter_init);
    GET(tree_next,variant_iter_next);
    GET(tree_at,array_operator_index_const);
    GET(tree_value,dictionary_operator_index_const);
    GDExtensionInterfaceGetVariantFromTypeConstructor from_type;
    GDExtensionInterfaceGetVariantToTypeConstructor to_type;
    GET(from_type,get_variant_from_type_constructor);
    GET(to_type,get_variant_to_type_constructor);
    unpack_bytes=to_type(BYTE_ARRAY);
    pack_bytes=from_type(BYTE_ARRAY);
    pack_string=from_type(STRING);
    pack_integer=from_type(GDEXTENSION_VARIANT_TYPE_INT);
    tree_boolean=from_type(GDEXTENSION_VARIANT_TYPE_BOOL);
    if (!unpack_bytes || !pack_bytes) return 0;
    GET(destroy,variant_destroy);
    GET(bytes_write,packed_byte_array_operator_index);
    GET(bytes_read,packed_byte_array_operator_index_const);
    GET(numbers_read,packed_float64_array_operator_index_const);
    GET(movie_construct,classdb_construct_object3);
    GET(movie_attach,object_set_instance);
    GET(movie_method,classdb_get_method_bind);
    GET(movie_call,object_method_bind_ptrcall);
    GET(movie_destroy,object_destroy);
    GET(movie_ref,ref_get_object);
    GET(movie_utf8,string_to_utf8_chars);
    GET(movie_error,print_error);
#undef GET
    settings->minimum_initialization_level=GDEXTENSION_INITIALIZATION_SCENE;
    settings->initialize=init;
    settings->deinitialize=done;
    settings->userdata=NULL;
    return 1;
}
