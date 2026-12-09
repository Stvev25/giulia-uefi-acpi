# giulia (OnePlus Ace 5 / 13R, SM8650) — Windows on ARM bring-up

Work-in-progress port of **Windows 11 ARM64** to the OnePlus Ace 5 / 13R
(codename `giulia`, Qualcomm SM8650 "Lanai").

The UEFI firmware is [Mu-Silicium](https://github.com/Project-Silicium/Mu-Silicium)
plus a set of ACPI tables and DXE drivers taken from
[DianKuang0120/giulia-acpi-archive](https://github.com/DianKuang0120/giulia-acpi-archive).

**Current state: Windows PE boots, full Windows installation hangs during early
kernel start-up.** Help wanted — see [Where we are stuck](#where-we-are-stuck).

---

## Status

| Stage | State | Notes |
|---|---|---|
| Mu UEFI boots | ✅ | ACPI tables installed via `AcpiTablesDxe` |
| WinPE (BYDJ PE, 26H1) | ✅ | boots to `cmd.exe` |
| Windows 11 Pro 26300 install | ✅ | applied to a 85.8 GB NTFS partition with wimlib |
| `winload.efi` / KEP patching | ✅ | `[WINLOAD] Detected Codebase Semester = Giulia26300` |
| Kernel start | ❌ | **hangs immediately**, no `ntbtlog.txt`, no crash dump, no USB |
| Android / Linux | unaffected | `boot_a` holds the stock Android boot image |

Earlier builds with an unpatched MADT reset the SoC into Qualcomm diag mode
(900E). After fixing the GICC UIDs the reset became a silent hang, i.e. the
kernel gets further but still dies before any driver is loaded.

---

## Repository layout

```
drivers/                    DXE drivers (from the giulia ACPI archive)
  AcpiTablesDxe/            installs the ACPI tables from embedded data
  PsciDiagDxe/              PSCI diagnostics
  FdtDxe/                   exposes the ABL device tree as a configuration table
  LogToFileDxe/             writes the UEFI log to \log.txt on the ESP
dsdt/                       hand-written DSDT sources
  DSDT_single.asl           1 CPU
  DSDT_full_ufs_pcie.asl    CPUs + UFS + PCIe root complexes + SMMU
tables/                     MADT / FADT / GTDT binaries
ref/                        reference tables from a working SM8650 Windows device
  Lenovo-TB321FU-DSDT.aml   Lenovo Tab (SM8650) DSDT — **very useful**
tools/
  patch_kep.py              adds a ShellCodeOffset field to the KEP semester table
  fix_uid.py                sets ACPI Processor UID / enabled flag per GICC
  strip_its.py              removes a MADT structure (e.g. GIC ITS)
  trim_apic.py              enables only the first N GICCs
  gen_acpi_data.py          generates AcpiTablesData.c from .aml files
  fix_fadt.py               rewrites FADT flags / ARM_BOOT_ARCH and fixes checksum
.github/workflows/
  build.yml                 plain build (CPU-only DSDT)
  build-single.yml          1 CPU
  build-fix1.yml            KEP shellcode-offset fix
  build-fix2.yml            full UFS/PCIe DSDT
  build-matrix.yml          uidfix / noits variants
  build-fadtfix.yml         FADT flags fix
  build-nokep.yml           diagnostic build with KEP disabled
  decompile.yml             disassembles ref/*.aml with iasl
giulia-src-changes.patch    changes to Mu-Silicium (giuliaPkg + LanaiPkg errata)
```

Every workflow produces `Mu-giulia-0.img`, an Android boot image that can be
flashed to `boot_a`:

```bash
fastboot flash boot_a Mu-giulia-0.img
```

To return to Android:

```bash
fastboot flash boot_a <stock boot_a.img>
```

---

## Findings so far

### 1. KEP cannot patch winload of build 26300 (fixed here)

Mu patches `winload.efi` (`TransferToKernel`) at an offset taken from a table of
Windows "codebase semesters". The shellcode is copied to
`TransferToKernel - ShellCodeSize`.

Windows 26300 places `TransferToKernel` at `.text+0x80`; subtracting the
shellcode size lands **before** `.text`, in read-only memory, and the patched
branch faults.

`tools/patch_kep.py` adds a `ShellCodeOffset` field and uses `.text+0x208`
(a padding hole in that build). Result:

```
[KEP] Winload .text Memory Range = 0xA3B30000 - 0xA3DD5E00
[WINLOAD] Detected Codebase Semester = Giulia26300
[WINLOAD] Injected Shell Code at 0xA3B30208
[WINLOAD] Patched Branch Instruction at 0xA3B35930
```

### 2. MADT problems in the inherited table

* All eight GICC entries carry **ACPI Processor UID = 1** and `flags = 0`
  (not enabled). Fixed by `tools/fix_uid.py` (UID = index).
* The GIC ITS structure points at `0x17140000`. Removing it (`strip_its.py`)
  did not change the outcome.

### 3. FADT looks hand-edited

`tables/FACP.aml` has `flags = 0x00300000` and `ARM_BOOT_ARCH = 0x0101`.
`HW_REDUCED_ACPI` (bit 16) and PSCI (bit 1) are **not** set, which makes Windows
look for legacy PM blocks and an SCI interrupt that do not exist.
`tools/fix_fadt.py` rewrites them to `0x00030000` / `0x0002`. **This did not fix
the hang**, but the values are very likely wrong in the original table.

### 4. What a working SM8650 device looks like

`ref/Lenovo-TB321FU-DSDT.aml` (Lenovo Tab, SM8650, ships Windows) decompiles to a
much richer device tree than ours — `CLKC`, `PEP0`, `PDC0`, `AOSS`, `SPMI`,
`PM01/PMB1/PMB7/PMBM/PMK0/PVE8` (PMIC), `GPU0` (`QCOM8075`, MDSS at `0x0AE00000`),
`PCI0`, `UFS0` (`QCOM24A5`), `WLAN`, `BTH0`, `I2C*`, `SPI*`, `UART`, processor
containers (`ACPI0010`).

Our DSDT only describes CPUs, UFS, PCIe and a few extras. GIC/ITS are described
only in the MADT, as on the reference unit.

---

## Where we are stuck

The Windows kernel hangs so early that:

* no `Windows\ntbtlog.txt` is written although `bcdedit /set {default} bootlog Yes`,
* no `Windows\Minidump\*.dmp` is produced,
* the phone never enumerates USB again until it is power cycled.

`bootstatuspolicy` is `DisplayAllFailures` and `CrashControl\AutoReboot = 0`, so a
bugcheck would stay on screen instead of rebooting — the screen stays black,
which suggests the kernel dies before the boot graphics/display path is set up.

Things already ruled out:

| Hypothesis | Result |
|---|---|
| KEP patch wrong | build with KEP disabled (`build-nokep.yml`) behaves identically |
| GICC UID all = 1 | fixed → reset turned into a hang, still no boot |
| GIC ITS access trapped by the EL2 hypervisor | ITS removed → identical |
| BCD produced by hand | regenerated with `bcdboot` (ARM64 files verified) → identical |
| Windows image incomplete | all key files present, 15.9 GB applied |
| Boot media (winload/build) | two different builds (27788 ESD, 26300 ISO) fail the same way |

What is most likely missing, based on
[0Re0-8192/rm9-windows-arm64](https://github.com/0Re0-8192/rm9-windows-arm64)
(RedMagic 9 Pro, same SoC, **full Windows working**):

1. **UEFI-side platform bring-up** — their `MuChain` powers up PCIe0 + WLAN,
   sets UFS power-on write protection, talks to the ADSP over `pmic_glink` for
   battery data, probes the touch controller, and **keeps the Gunyah watchdog
   alive across `ExitBootServices`**. Mu-Silicium does none of this.
2. **A far richer DSDT** — clock/RPMh, PMIC, PEP, PDC, AOSS, SPMI, GPU, WLAN,
   BT, and the processor-container hierarchy.
3. **IORT / SMMU description** — the inherited tables have none; the archive
   notes mention an unhandled SMMU context fault (`SID 0x1c00`).

---

## How to build

Everything runs in GitHub Actions; no local toolchain is needed.

1. Pick a workflow under *Actions* (e.g. `build-fadtfix`).
2. Run it, download the `giulia-*` artifact.
3. `fastboot flash boot_a Mu-giulia-0.img`.

The workflows clone Mu-Silicium, drop in `drivers/`, apply
`giulia-src-changes.patch`, compile the ACPI tables with `iasl`, regenerate
`AcpiTablesData.c`, and run `build_uefi.py -d giulia`.

---

## Hardware notes (giulia)

| Resource | Value |
|---|---|
| GICD | `0x17100000` |
| GICR | `0x17180000`, stride `0x40000` |
| GIC ITS | `0x17140000` |
| PCIe0 ECAM | `0x60100000`, bus 0..15 |
| PCIe1 ECAM | `0x40100000`, bus 0..255 |
| UFS HC | `0x1D84000`, IRQ GSI `0xE9` |
| SMMU (apps) | `0x15000000` |
| MDSS | `0x0AE00000` |
| UART | `0x898000` |
| CPU | 2× A520 + 5× A720 + 1× X4, MPIDR `0x80000000 \| Aff1` |

Partition layout used during the experiments (UFS, 4096-byte logical sectors):

| # | Name | Size | Purpose |
|---|---|---|---|
| 16 | ESP | 512 MB | original Linux boot chain (now type `0700`, disabled) |
| 17 | Windows | 40 GB | exFAT shared volume |
| 18 | BYDJPE | 2 GB | ESP for Windows/PE: `bootmgfw.efi`, `BCD`, `sources\boot.wim` |
| 19 | WIN11 | 85.8 GB | Windows 11 Pro 26300 |

---

## References

* [DianKuang0120/giulia-acpi-archive](https://github.com/DianKuang0120/giulia-acpi-archive) — giulia ACPI tables, DXE drivers, Mu-Silicium patch (base of this repo)
* [0Re0-8192/rm9-windows-arm64](https://github.com/0Re0-8192/rm9-windows-arm64) — **working** full Windows on SM8650 (RedMagic 9 Pro)
* [SharkyWoA](https://github.com/SharkyWoA) — SM8550 Windows driver suite (Adreno KMD, WCN7850, audio, …)
* [WOA-Project/windows_silicon_qcom_lanai](https://github.com/WOA-Project/windows_silicon_qcom_lanai) — Snapdragon 8 Gen 3 Windows BSP notes (incl. `docs/NTDBG.md`, kernel debugging over USB)
* Lenovo TB321FU DSDT — `ref/Lenovo-TB321FU-DSDT.aml`

---

## Contributing

If you have a working SM8650 Windows bring-up, a **known-good MADT/FADT/IORT**
for Lanai, or know why this kernel hangs before it writes a boot log, please open
an issue — a diff of our tables against a working device would be extremely
useful.

**Warning**: running Windows on a phone without power/thermal management has
already destroyed hardware in similar projects (swollen batteries, rewritten
GPTs). Do not leave an unattended Windows running on this device.
