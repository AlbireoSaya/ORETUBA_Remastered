"""Minimal Win32 x86 thread ABI setup for Lucifen Unicorn guest probes.

This installs the flat data segments used for guest DS/ES/SS, the NT_TIB fields
needed by the mapped stack and x86 SEH prologue, and FS-to-TEB. It does not
emulate Win32 APIs or dispatch exceptions.
"""
from __future__ import annotations

import struct


PAGE_SIZE = 0x1000
DEFAULT_TEB_BASE = 0x03100000
DEFAULT_GDT_BASE = 0x03101000
SEH_CHAIN_END = 0xFFFFFFFF


def _u32(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 0xFFFFFFFF:
        raise ValueError(f"{name} must be a u32")
    return value


def _data_segment_descriptor(base: int, limit: int, flags: int, cpl: int) -> bytes:
    """Build a writable 32-bit data descriptor matching the guest CPL."""
    access = 0x93 | (cpl << 5)  # present | DPL=CPL | code/data | writable | accessed
    descriptor = (
        (limit & 0xFFFF)
        | ((base & 0xFFFFFF) << 16)
        | (access << 40)
        | ((((limit >> 16) & 0x0F) | (flags << 4)) << 48)
        | (((base >> 24) & 0xFF) << 56)
    )
    return struct.pack("<Q", descriptor)


def install_win32_x86_thread_abi(
    uc,
    *,
    stack_limit: int,
    stack_base: int,
    teb_base: int = DEFAULT_TEB_BASE,
    gdt_base: int = DEFAULT_GDT_BASE,
) -> dict:
    """Map a minimal x86 TEB/GDT and load FS through a protected-mode selector.

    The caller must already have mapped the stack described by [stack_limit,
    stack_base). The guest must be Unicorn x86/32. Dedicated pages are mapped
    for the TEB and GDT; overlapping mappings are reported by Unicorn.
    """
    from unicorn import UC_PROT_ALL
    from unicorn.x86_const import (
        UC_X86_REG_DS,
        UC_X86_REG_ES,
        UC_X86_REG_FS,
        UC_X86_REG_GDTR,
        UC_X86_REG_SS,
        UC_X86_REG_CS,
    )

    stack_limit = _u32("stack_limit", stack_limit)
    stack_base = _u32("stack_base", stack_base)
    teb_base = _u32("teb_base", teb_base)
    gdt_base = _u32("gdt_base", gdt_base)
    if stack_limit >= stack_base:
        raise ValueError("stack_limit must be below stack_base")
    if teb_base % PAGE_SIZE or gdt_base % PAGE_SIZE:
        raise ValueError("TEB and GDT bases must be page aligned")
    if teb_base == gdt_base:
        raise ValueError("TEB and GDT must use distinct pages")
    for name, start, end in (
        ("TEB", teb_base, teb_base + PAGE_SIZE),
        ("GDT", gdt_base, gdt_base + PAGE_SIZE),
    ):
        if end > 0x100000000 or (start < stack_base and stack_limit < end):
            raise ValueError(f"{name} mapping overlaps the x86 stack or address space")

    uc.mem_map(teb_base, PAGE_SIZE, UC_PROT_ALL)
    uc.mem_map(gdt_base, PAGE_SIZE, UC_PROT_ALL)

    # NT_TIB is the first 0x1c bytes of a 32-bit TEB. These values describe
    # the actual mapped guest stack and the clean-thread SEH chain terminator.
    teb = bytearray(PAGE_SIZE)
    struct.pack_into("<III", teb, 0x00, SEH_CHAIN_END, stack_base, stack_limit)
    struct.pack_into("<I", teb, 0x18, teb_base)  # NT_TIB.Self
    uc.mem_write(teb_base, bytes(teb))

    # Match selector RPL/DPL to the current Unicorn code-segment CPL. The
    # tested PE instructions need flat 32-bit DS/ES/SS address semantics; this
    # does not emulate Windows privilege transitions.
    cpl = uc.reg_read(UC_X86_REG_CS) & 0x3
    teb_descriptor = _data_segment_descriptor(teb_base, PAGE_SIZE - 1, flags=0x4, cpl=cpl)
    flat_descriptor = _data_segment_descriptor(0, 0xFFFFF, flags=0xC, cpl=cpl)
    uc.mem_write(gdt_base, bytes(8) + teb_descriptor + flat_descriptor)
    uc.reg_write(UC_X86_REG_GDTR, (0, gdt_base, 23, 0))
    fs_selector = (1 << 3) | cpl
    flat_data_selector = (2 << 3) | cpl
    for register in (UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_SS):
        uc.reg_write(register, flat_data_selector)
    uc.reg_write(UC_X86_REG_FS, fs_selector)
    if uc.reg_read(UC_X86_REG_FS) != fs_selector:
        raise RuntimeError("Unicorn did not retain the configured x86 FS selector")

    return {
        "teb_base": teb_base,
        "gdt_base": gdt_base,
        "emulator_cpl": cpl,
        "fs_selector": fs_selector,
        "flat_data_selector": flat_data_selector,
        "ds_selector": uc.reg_read(UC_X86_REG_DS),
        "es_selector": uc.reg_read(UC_X86_REG_ES),
        "ss_selector": uc.reg_read(UC_X86_REG_SS),
        "exception_list_initial": SEH_CHAIN_END,
        "stack_limit": stack_limit,
        "stack_base": stack_base,
        "teb_size": PAGE_SIZE,
        "gdt_limit": 23,
    }
