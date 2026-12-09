#!/usr/bin/env python3
"""Trim the MADT (APIC.aml) so that only N GICC entries are Processor Enabled.

Usage: trim_apic.py <APIC.aml> <count> <output.aml>
"""
import struct
import sys

src, count, dst = sys.argv[1], int(sys.argv[2]), sys.argv[3]
blob = bytearray(open(src, "rb").read())

off = 44
gicc = []
while off + 2 <= len(blob):
    kind = blob[off]
    length = blob[off + 1]
    if length == 0:
        break
    if kind == 0x0B:            # GICC
        gicc.append(off)
    off += length

for index, o in enumerate(gicc):
    flags = struct.unpack_from("<I", blob, o + 12)[0]
    flags = (flags | 1) if index < count else (flags & ~1)
    struct.pack_into("<I", blob, o + 12, flags)

blob[9] = 0
blob[9] = (0x100 - (sum(blob) & 0xFF)) & 0xFF
open(dst, "wb").write(blob)

enabled = sum(1 for o in gicc if struct.unpack_from("<I", blob, o + 12)[0] & 1)
print(f"{dst}: {len(gicc)} GICC, {enabled} enabled, checksum {'ok' if (sum(blob) & 0xFF) == 0 else 'BAD'}")
