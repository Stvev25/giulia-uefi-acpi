#!/usr/bin/env python3
"""Fix the ACPI Processor UID field of every GICC in a MADT table.

All GICC entries in the SM8650 tables produced so far carry UID 1, which makes
Windows match every redistributor to the same processor object.  Set UID to the
CPU interface index instead.

Usage: fix_uid.py <in.aml> <out.aml> [enabled_count]
"""
import struct
import sys

src, dst = sys.argv[1], sys.argv[2]
enabled = int(sys.argv[3]) if len(sys.argv) > 3 else 0

b = bytearray(open(src, "rb").read())
off = 44
index = 0
while off + 2 <= len(b):
    kind = b[off]
    length = b[off + 1]
    if length == 0:
        break
    if kind == 0x0B:  # GICC
        struct.pack_into("<I", b, off + 12, index)          # ACPI Processor UID
        flags = struct.unpack_from("<I", b, off + 16)[0]
        if enabled == 0 or index < enabled:
            flags |= 1
        else:
            flags &= ~1
        struct.pack_into("<I", b, off + 16, flags)
        index += 1
    off += length

b[9] = 0
b[9] = (0x100 - (sum(b) & 0xFF)) & 0xFF
open(dst, "wb").write(b)
print(f"{dst}: {index} GICC entries, uid 0..{index-1}, enabled {enabled or 'all'}, checksum {'ok' if (sum(b) & 0xFF) == 0 else 'BAD'}")
