#!/usr/bin/env python3
"""Remove selected structures from a MADT (APIC) table and fix the checksum.

Usage: strip_its.py <in.aml> <out.aml> [type ...]

Default type to remove: 0x0F (GIC ITS).
"""
import struct
import sys

src, dst = sys.argv[1], sys.argv[2]
types = [int(t, 0) for t in sys.argv[3:]] or [0x0F]

b = bytearray(open(src, "rb").read())
header = b[:44]
out = bytearray(header)

off = 44
removed = []
while off + 2 <= len(b):
    kind = b[off]
    length = b[off + 1]
    if length == 0:
        break
    chunk = b[off:off + length]
    if kind in types:
        removed.append((kind, length))
    else:
        out += chunk
    off += length

struct.pack_into("<I", out, 4, len(out))
out[9] = 0
out[9] = (0x100 - (sum(out) & 0xFF)) & 0xFF

open(dst, "wb").write(out)
print(f"{dst}: {len(b)} -> {len(out)} bytes, removed {removed}, checksum {'ok' if (sum(out) & 0xFF) == 0 else 'BAD'}")
