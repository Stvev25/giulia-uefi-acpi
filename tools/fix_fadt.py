#!/usr/bin/env python3
"""Fix the SM8650 FADT: declare HW-reduced ACPI and PSCI.

The table shipped in the reference archive has flags 0x00300000 (bits 20/21,
which are reserved) instead of 0x00030000 (HW_REDUCED_ACPI | LOW_POWER_S0_IDLE),
and ARM_BOOT_ARCH 0x0101 instead of 0x0002 (PSCI compliant, SMC conduit).

Usage: fix_fadt.py <in.aml> <out.aml> [flags] [arm_boot_arch]
"""
import struct
import sys

src, dst = sys.argv[1], sys.argv[2]
flags = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0x00030000
arm = int(sys.argv[4], 0) if len(sys.argv) > 4 else 0x0002

b = bytearray(open(src, "rb").read())
if b[0:4] != b"FACP":
    raise SystemExit(f"not a FACP table: {b[0:4]!r}")

old_flags = struct.unpack_from("<I", b, 112)[0]
old_arm = struct.unpack_from("<H", b, 128)[0]
struct.pack_into("<I", b, 112, flags)
struct.pack_into("<H", b, 128, arm)

b[9] = 0
b[9] = (0x100 - (sum(b) & 0xFF)) & 0xFF
open(dst, "wb").write(b)
print(f"{dst}: flags 0x{old_flags:08x} -> 0x{flags:08x}, arm_boot 0x{old_arm:04x} -> 0x{arm:04x}, "
      f"checksum {'ok' if (sum(b) & 0xFF) == 0 else 'BAD'}")
