#!/usr/bin/env python3
"""Patch Mu-Silicium's KEP so the shellcode can be placed at an explicit offset.

Some winload builds (e.g. 26300) put TransferToKernel at .text+0x80, which makes
the default placement (function_address - shellcode_size) land *before* .text,
in read-only memory.  This adds a per-semester ShellCodeOffset field.
"""
from pathlib import Path

H = Path("Silicon/Silicium/SiliciumPkg/Library/KernelErrataPatcherLib/Winload.h")
C = Path("Silicon/Silicium/SiliciumPkg/Library/KernelErrataPatcherLib/Winload.c")

OLD_STRUCT = (
    "struct {\n"
    "  CHAR8  *Name;\n"
    "  UINT16  TransferToKernelOffset;\n"
    "  UINT32  TargetInstruction;\n"
    "} CodebaseSemester[] = {\n"
)

NEW_STRUCT = (
    "struct {\n"
    "  CHAR8  *Name;\n"
    "  UINT16  TransferToKernelOffset;\n"
    "  UINT32  TargetInstruction;\n"
    "  UINT16  ShellCodeOffset;\n"
    "} CodebaseSemester[] = {\n"
    "  {\n"
    '    .Name                   = "Giulia26300",\n'
    "    .TransferToKernelOffset = 0x80,\n"
    "    .TargetInstruction      = 0xD2800002,\n"
    "    .ShellCodeOffset        = 0x208\n"
    "  },\n"
)

s = H.read_text()
if OLD_STRUCT not in s:
    raise SystemExit("Winload.h: struct pattern not found")
if "Giulia26300" not in s:
    s = s.replace(OLD_STRUCT, NEW_STRUCT, 1)
    H.write_text(s)

t = C.read_text()
OLD_ADDR = "    EFI_PHYSICAL_ADDRESS NewTransferToKernelAddr = TransferToKernelAddr - ShellCodeSize;"
NEW_ADDR = (
    "    EFI_PHYSICAL_ADDRESS NewTransferToKernelAddr = "
    "(CodebaseSemester[i].ShellCodeOffset != 0) ? "
    "(mWinloadBase + CodebaseSemester[i].ShellCodeOffset) : "
    "(TransferToKernelAddr - ShellCodeSize);"
)
if OLD_ADDR in t:
    t = t.replace(OLD_ADDR, NEW_ADDR, 1)
    C.write_text(t)
elif "ShellCodeOffset" not in t:
    raise SystemExit("Winload.c: address pattern not found")

print("KEP shellcode-offset support applied")
