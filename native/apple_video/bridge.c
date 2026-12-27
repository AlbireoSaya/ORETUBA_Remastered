/* Godot 4.7 binding. A separate RefCounted owns each playback, including
 * partially opened sessions and playback objects removed on a skip. */
#include "gdextension_interface.h"
#include "reader.h"

#define BYTES GDEXTENSION_VARIANT_TYPE_PACKED_BYTE_ARRAY
#define STRING GDEXTENSION_VARIANT_TYPE_STRING
#define NAME GDEXTENSION_VARIANT_TYPE_STRING_NAME
#define FLOAT GDEXTENSION_VARIANT_TYPE_FLOAT
_Static_assert(sizeof(uintptr_t) == 8, "64-bit target required");

static GDExtensionClassLibraryPtr library;
static GDExtensionInterfaceClassdbRegisterExtensionClass6 register_class;
static GDExtensionInterfaceClassdbRegisterExtensionClassMethod register_method;
static GDExtensionInterfaceClassdbUnregisterExtensionClass unregister_class;
static GDExtensionInterfaceClassdbConstructObject3 construct;
static GDExtensionInterfaceObjectSetInstance attach;
static GDExtensionInterfaceClassdbGetMethodBind bind_method;
static GDExtensionInterfaceObjectMethodBindPtrcall invoke;
static GDExtensionInterfaceMemAlloc2 allocate;
static GDExtensionInterfaceMemFree2 release;
static GDExtensionInterfaceStringNameNewWithLatin1Chars name;
static GDExtensionInterfaceStringNewWithLatin1Chars string;
static GDExtensionInterfaceStringToUtf8Chars utf8;
static GDExtensionInterfaceVariantGetType type;
static GDExtensionInterfaceVariantDestroy clear;
static GDExtensionInterfaceVariantGetPtrDestructor destroy;
static GDExtensionInterfacePackedByteArrayOperatorIndex data;
static GDExtensionVariantFromTypeConstructorFunc from_bytes, from_float;
static GDExtensionTypeFromVariantConstructorFunc to_float;
static GDExtensionVariantGetInternalPtrFunc string_ptr;
static GDExtensionPtrConstructor new_bytes;
static GDExtensionPtrBuiltInMethod resize;
static GDExtensionMethodBindPtr notification;
static uintptr_t cls, base;
static int registered;

typedef struct { WLReader *reader; } Instance;

static GDExtensionObjectPtr create_instance(void *unused, GDExtensionBool notify) {
    (void)unused;
    Instance *state = allocate(sizeof *state, 0);
    if (!state) return NULL;
    state->reader = NULL;
    void *object = construct(&base);
    if (!object) { release(state, 0); return NULL; }
    attach(object, &cls, state);
    if (notify) {
        int64_t what = 0;
        GDExtensionBool reversed = 0;
        const void *args[] = { &what, &reversed };
        invoke(notification, object, args, NULL);
    }
    return object;
}

static void free_instance(void *unused, void *ptr) {
    (void)unused;
    Instance *state = ptr;
    if (state->reader) wl_close(state->reader);
    release(state, 0);
}

static uint8_t *reserve(void *bytes, size_t size) {
    int64_t n = (int64_t)size, result = -1;
    const void *args[] = { &n };
    resize(bytes, args, &result, 1);
    return !result && size ? data(bytes, 0) : NULL;
}

enum { OPEN, VIDEO, AUDIO };
static void call(void *kind, void *ptr, const GDExtensionConstVariantPtr *args, GDExtensionInt count,
                 GDExtensionVariantPtr result, GDExtensionCallError *error) {
    Instance *state = ptr;
    uintptr_t method = (uintptr_t)kind;
    double time = 0;
    error->error = GDEXTENSION_CALL_OK;
    if (count != (method == OPEN ? 2 : method == VIDEO ? 1 : 0)) return;
    if (count) {
        if (type(args[count-1]) != FLOAT) return;
        to_float(&time, (void *)args[count-1]);
        if (!(time >= 0 && time <= 86400)) return;
    }
    if (method == OPEN) {
        if (state->reader || type(args[0]) != STRING) return;
        char path[4096];
        void *str = string_ptr((void *)args[0]);
        int64_t n = utf8(str, NULL, 0);
        if (n < 5 || n >= (int64_t)sizeof path || utf8(str, path, n) != n) return;
        path[n] = 0;
        if (path[0] != '/' || __builtin_memcmp(path+n-4, ".mp4", 4)) return;
        for (int64_t i=0; i<n; ++i) if (!path[i]) return;
        double duration = 0;
        state->reader = wl_open(path, time, &duration);
        if (state->reader) { clear(result); from_float(result, &duration); }
        return;
    }
    if (!state->reader) return;
    uint64_t bytes[4];
    new_bytes(bytes, NULL);
    int ok = method == VIDEO ? wl_video(state->reader, time, reserve, bytes)
                             : wl_audio(state->reader, reserve, bytes);
    if (ok >= 0) {
        clear(result);
        from_bytes(result, bytes);
    } else {
        wl_close(state->reader);
        state->reader = NULL;
    }
    destroy(BYTES)(bytes);
}

static void initialize(void *unused, GDExtensionInitializationLevel level) {
    (void)unused;
    if (level != GDEXTENSION_INITIALIZATION_SCENE) return;
    uintptr_t key=0, empty=0, text=0;
    name(&cls, "WinglessAppleVideo", 0);
    name(&base, "RefCounted", 0);
    name(&empty, "", 0);
    string(&text, "");
    GDExtensionClassCreationInfo6 info = {0};
    info.is_exposed = 1;
    info.create_instance_func = create_instance;
    info.free_instance_func = free_instance;
    register_class(library, &cls, &base, &info);
    const char *names[] = { "open_movie", "next_frame", "next_audio" };
    for (uintptr_t i=0; i<3; ++i) {
        name(&key, names[i], 0);
        GDExtensionPropertyInfo ret = {i == OPEN ? FLOAT : BYTES, &empty, &empty, 0, &text, 6};
        GDExtensionClassMethodInfo method = {0};
        method.name = &key;
        method.method_userdata = (void *)i;
        method.call_func = call;
        method.method_flags = GDEXTENSION_METHOD_FLAG_NORMAL | GDEXTENSION_METHOD_FLAG_VARARG;
        method.has_return_value = 1;
        method.return_value_info = &ret;
        register_method(library, &cls, &method);
        destroy(NAME)(&key);
    }
    destroy(NAME)(&empty);
    destroy(STRING)(&text);
    registered = 1;
}

static void deinitialize(void *unused, GDExtensionInitializationLevel level) {
    (void)unused;
    if (level != GDEXTENSION_INITIALIZATION_SCENE || !registered) return;
    unregister_class(library, &cls);
    destroy(NAME)(&base);
    destroy(NAME)(&cls);
    registered = 0;
}

__attribute__((visibility("default")))
GDExtensionBool wingless_apple_video_init(GDExtensionInterfaceGetProcAddress proc,
        GDExtensionClassLibraryPtr lib, GDExtensionInitialization *settings) {
    library = lib;
    GDExtensionInterfaceGetVariantFromTypeConstructor from;
    GDExtensionInterfaceGetVariantToTypeConstructor to;
    GDExtensionInterfaceGetVariantGetInternalPtrFunc internal;
    GDExtensionInterfaceVariantGetPtrConstructor ctor;
    GDExtensionInterfaceVariantGetPtrBuiltinMethod builtin;
#define GET(dest, sym) do { GDExtensionInterfaceFunctionPtr fn = proc(#sym); if (!fn) return 0; __builtin_memcpy(&dest, &fn, sizeof dest); } while (0)
    GET(register_class, classdb_register_extension_class6);
    GET(register_method, classdb_register_extension_class_method);
    GET(unregister_class, classdb_unregister_extension_class);
    GET(construct, classdb_construct_object3);
    GET(attach, object_set_instance);
    GET(bind_method, classdb_get_method_bind);
    GET(invoke, object_method_bind_ptrcall);
    GET(allocate, mem_alloc2);
    GET(release, mem_free2);
    GET(name, string_name_new_with_latin1_chars);
    GET(string, string_new_with_latin1_chars);
    GET(utf8, string_to_utf8_chars);
    GET(type, variant_get_type);
    GET(clear, variant_destroy);
    GET(destroy, variant_get_ptr_destructor);
    GET(data, packed_byte_array_operator_index);
    GET(from, get_variant_from_type_constructor);
    GET(to, get_variant_to_type_constructor);
    GET(internal, variant_get_ptr_internal_getter);
    GET(ctor, variant_get_ptr_constructor);
    GET(builtin, variant_get_ptr_builtin_method);
#undef GET
    from_bytes = from(BYTES);
    from_float = from(FLOAT);
    to_float = to(FLOAT);
    string_ptr = internal(STRING);
    new_bytes = ctor(BYTES, 0);
    uintptr_t key=0, object=0;
    name(&key, "resize", 0);
    resize = builtin(BYTES, &key, 848867239LL);
    destroy(NAME)(&key);
    name(&object, "Object", 0);
    name(&key, "notification", 0);
    notification = bind_method(&object, &key, 4023243586LL);
    destroy(NAME)(&key);
    destroy(NAME)(&object);
    if (!from_bytes || !from_float || !to_float || !string_ptr || !new_bytes || !resize || !notification) return 0;
    settings->minimum_initialization_level = GDEXTENSION_INITIALIZATION_SCENE;
    settings->initialize = initialize;
    settings->deinitialize = deinitialize;
    settings->userdata = NULL;
    return 1;
}
