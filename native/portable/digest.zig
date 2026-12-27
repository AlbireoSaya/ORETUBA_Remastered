// Use Zig's standard implementation in distinct CPU-specific objects.
// Apple builds already include SHA2 on arm64 and need no second object.
const std = @import("std");
const builtin = @import("builtin");
const cpu = builtin.cpu;
const x86_sha = cpu.arch == .x86_64 and
    std.Target.x86.featureSetHasAll(cpu.features, .{ .sha, .avx2 });
const arm_sha = cpu.arch == .aarch64 and builtin.os.tag == .linux and
    std.Target.aarch64.featureSetHas(cpu.features, .sha2);

comptime {
    @export(&digest, .{ .name = if (x86_sha) "wingless_sha256_ni" else if (arm_sha) "wingless_sha256_arm" else "wingless_sha256" });
}

fn digest(data: [*]const u8, size: usize, hex: *[65]u8) callconv(.c) void {
    var bytes: [32]u8 = undefined;
    std.crypto.hash.sha2.Sha256.hash(data[0..size], &bytes, .{});
    hex[0..64].* = std.fmt.bytesToHex(bytes, .lower);
    hex[64] = 0;
}
