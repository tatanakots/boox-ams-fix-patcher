# Boox AMS Fix Patcher

> Automatic patching tool for BOOX firmware `services.jar` files to fix Magisk App crashes.

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)]()
[![License](https://img.shields.io/badge/License-MIT-green.svg)]()

## Overview

This project provides an automated patching tool for BOOX firmware **4.1+** `services.jar` files, fixing the Magisk App crash caused by a NullPointerException in `ActivityManagerService.addPackageDependency()`.

The [original project](https://github.com/dynamicfire/boox-ams-fix/) provides a pre-patched `services.jar` specifically for firmware 4.1.x. Since firmware 4.2+ uses a different `services.jar`, this tool was created to dynamically locate and patch the vulnerable bytecode for any firmware version.

## Problem

On BOOX firmware 4.1+, Magisk App crashes with a `NullPointerException` in `ActivityManagerService.addPackageDependency()`. The root cause: Boox's WebView tracking code unconditionally accesses `ProcessRecord.info.packageName`, but Magisk's root daemon (uid 0) is not in the system's PidMap, so `ProcessRecord` is null and causes an NPE.

## Download Pre-Patched Modules

If you just want to fix your device without patching manually, download the ready-to-flash Magisk module from:

**👉 [boox-ams-fix-packs Releases](https://github.com/tatanakots/boox-ams-fix-packs/releases)**

Select the module package matching your device and firmware version, then flash it via `adb`.

## How It Works

The patcher performs a single-byte modification to `classes.dex` within `services.jar`. Since offset locations vary across firmware versions, the tool dynamically locates the vulnerable `if-eqz` instruction in `addPackageDependency()` and patches its jump target:

> Example from BOOXOS 4.2-rel on Leaf5C (`classes.dex`):

```
Offset:    0x002b2fee
Before:    38 01 33 00    (if-eqz v1, +0x33 → Boox WebView code → NPE)
After:     38 01 3F 00    (if-eqz v1, +0x3F → return-void)
```

When `ProcessRecord` is null (root processes), the jump now redirects to `return-void` instead of crashing. Normal applications with valid `ProcessRecord` are unaffected.

After patching, the tool recalculates the DEX SHA-1 signature and Adler-32 checksum to ensure the file is loadable by the Android Runtime.

## Usage

### Basic

```bash
python patcher.py -j services.jar
```

### With Output Path

```bash
python patcher.py -j services.jar -o services_patched.jar
```

### Options

| Option | Description |
|--------|-------------|
| `-j, --jar` | Input JAR file (required) |
| `-o, --output` | Output JAR file (patches in place if not specified) |
| `-d, --debug` | Enable debug output |

## Workflow

```
Input JAR (services.jar)
    │
    ▼
┌─────────────────────────────┐
│  1. Extract classes.dex     │
└─────────────────────────────┘
    │
    ▼
┌─────────────────────────────┐
│  2. Auto-patch DEX bytecode │ ──► Locate addPackageDependency()
└─────────────────────────────┘   in ActivityManagerService
    │                               and patch jump offset
    ▼
┌─────────────────────────────┐
│  3. Fix DEX checksums       │ ──► Recalculate SHA-1 & Adler-32
└─────────────────────────────┘
    │
    ▼
┌─────────────────────────────┐
│  4. Update JAR in place     │
└─────────────────────────────┘
    │
    ▼
Output: Patched services.jar
```

## Project Structure

```
boox-ams-fix-patcher/
├── patcher.py              # Main entry point
└── tools/
    ├── autopatchdex.py     # DEX bytecode patcher
    ├── fixchecksum.py      # DEX checksum fixer
    └── packtools.py        # JAR extractor/updater
```

## Requirements

- Python 3.8+
- No external dependencies (uses only standard library)

## Acknowledgments

- [topjohnwu/Magisk](https://github.com/topjohnwu/Magisk) — Root solution
- [dynamicfire/boox-ams-fix](https://github.com/dynamicfire/boox-ams-fix/) — Original patch concept for firmware 4.1.x
- [Kisuke-CZE/Palma_2_Pro-tips](https://github.com/Kisuke-CZE/Palma_2_Pro-tips#rooting-palma-2-pro) — Palma 2 Pro rooting guide

## License

MIT License
