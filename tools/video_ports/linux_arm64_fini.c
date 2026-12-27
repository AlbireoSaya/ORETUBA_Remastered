/*
 * Zig 0.14.1 links this glibc DSO without crtbeginS.o. C++ still registers
 * static destructors against &__dso_handle. Drain just this module's list
 * before Godot unmaps it, while its code and data are still valid.
 */
extern void __cxa_finalize(void *);
extern char __dso_handle;
__attribute__((destructor(101))) static void finalize_plugin(void) {
    __cxa_finalize(&__dso_handle);
}
