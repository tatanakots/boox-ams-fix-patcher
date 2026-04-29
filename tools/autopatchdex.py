#!/usr/bin/env python3
"""
DEX Method Patcher

A utility to automatically locate and patch specific method offsets in DEX
(Dalvik Executable) files. This tool finds a target method by class and name,
locates a specific bytecode pattern (monitor-exit + if-eqz), and patches the
jump offset to redirect execution flow.

Usage:
    python autopatchdex.py [--file FILE] [--class CLASS_NAME] [--method METHOD_NAME]

Options:
    -f, --file FILE       Path to the DEX file (default: classes.dex)
    -c, --class CLASS    Full class name in DEX format (e.g., Lcom/android/server/am/ActivityManagerService;)
    -m, --method METHOD  Method name to locate (e.g., addPackageDependency)
    -v, --verbose        Enable verbose output
    --version            Show version information

Example:
    python autopatchdex.py -f classes.dex -c "Lcom/android/server/am/ActivityManagerService;" -m addPackageDependency

License: MIT
"""

import struct
import mmap
import os
import re
import sys
import argparse


def read_uleb128(data, offset):
    """Read an unsigned little-endian base-128 encoded value."""
    result = 0
    shift = 0
    while True:
        byte = data[offset]
        offset += 1
        result |= (byte & 0x7F) << shift
        if not (byte & 0x80):
            break
        shift += 7
    return result, offset


def find_method_offset_optimized(mm, target_class_name, target_method_name):
    """
    Locate the code offset of a specific method within a DEX file.

    Args:
        mm: Memory-mapped DEX file.
        target_class_name: Full class name in DEX format (e.g., Lcom/android/server/am/ActivityManagerService;).
        target_method_name: Name of the method to find.

    Returns:
        The code offset if found, None otherwise.
    """
    magic = mm[0:8]
    if not magic.startswith(b"dex"):
        return None

    string_ids_size, string_ids_off = struct.unpack("<II", mm[56:64])
    type_ids_size, type_ids_off = struct.unpack("<II", mm[64:72])
    method_ids_size, method_ids_off = struct.unpack("<II", mm[88:96])
    class_defs_size, class_defs_off = struct.unpack("<II", mm[96:104])

    def get_string(idx):
        off = struct.unpack(
            "<I", mm[string_ids_off + idx * 4 : string_ids_off + idx * 4 + 4]
        )[0]
        ptr = off
        length, ptr = read_uleb128(mm, ptr)
        return mm[ptr : ptr + length].decode("utf-8", errors="ignore")

    class_str_idx = -1
    method_str_idx = -1
    for i in range(string_ids_size):
        s = get_string(i)
        if s == target_class_name:
            class_str_idx = i
        if s == target_method_name:
            method_str_idx = i

    if class_str_idx == -1 or method_str_idx == -1:
        print(
            f"[-] String match failed: ClassIdx={class_str_idx}, MethodIdx={method_str_idx}",
            file=sys.stderr,
        )
        return None

    class_type_idx = -1
    for i in range(type_ids_size):
        s_idx = struct.unpack(
            "<I", mm[type_ids_off + i * 4 : type_ids_off + i * 4 + 4]
        )[0]
        if s_idx == class_str_idx:
            class_type_idx = i
            break
    if class_type_idx == -1:
        return None

    target_method_ids = []
    for i in range(method_ids_size):
        c_idx, _, n_idx = struct.unpack(
            "<HHI", mm[method_ids_off + i * 8 : method_ids_off + i * 8 + 8]
        )
        if c_idx == class_type_idx and n_idx == method_str_idx:
            target_method_ids.append(i)

    if not target_method_ids:
        return None

    for i in range(class_defs_size):
        c_idx = struct.unpack(
            "<I", mm[class_defs_off + i * 32 : class_defs_off + i * 32 + 4]
        )[0]
        if c_idx == class_type_idx:
            class_data_off = struct.unpack(
                "<I", mm[class_defs_off + i * 32 + 24 : class_defs_off + i * 32 + 28]
            )[0]
            if class_data_off == 0:
                continue

            ptr = class_data_off
            static_fields_size, ptr = read_uleb128(mm, ptr)
            instance_fields_size, ptr = read_uleb128(mm, ptr)
            direct_methods_size, ptr = read_uleb128(mm, ptr)
            virtual_methods_size, ptr = read_uleb128(mm, ptr)

            for _ in range(static_fields_size + instance_fields_size):
                _, ptr = read_uleb128(mm, ptr)
                _, ptr = read_uleb128(mm, ptr)

            last_idx = 0
            for _ in range(direct_methods_size):
                idx_diff, ptr = read_uleb128(mm, ptr)
                _, ptr = read_uleb128(mm, ptr)
                code_off, ptr = read_uleb128(mm, ptr)
                last_idx += idx_diff
                if last_idx in target_method_ids:
                    return code_off

            last_idx = 0
            for _ in range(virtual_methods_size):
                idx_diff, ptr = read_uleb128(mm, ptr)
                _, ptr = read_uleb128(mm, ptr)
                code_off, ptr = read_uleb128(mm, ptr)
                last_idx += idx_diff
                if last_idx in target_method_ids:
                    return code_off
    return None


def patch_dex_method(
    filename: str, class_name: str, method_name: str, verbose: bool = True
) -> bool:
    """
    Locate a method in a DEX file and patch its bytecode jump offset.

    Args:
        filename: Path to the DEX file.
        class_name: Full class name in DEX format.
        method_name: Name of the method to patch.
        verbose: If True, print detailed progress information.

    Returns:
        True if the patch was applied successfully, False otherwise.
    """
    if not os.path.exists(filename):
        print(f"[-] Error: File not found '{filename}'", file=sys.stderr)
        return False

    if verbose:
        print(f"[*] Analyzing: {class_name} -> {method_name}...")

    with open(filename, "r+b") as f:
        mm = mmap.mmap(f.fileno(), 0)

        code_off = find_method_offset_optimized(mm, class_name, method_name)

        if code_off:
            if verbose:
                print(
                    f"[+] Located method: {class_name} -> {method_name} at offset {hex(code_off)}"
                )

            insns_off = code_off + 16
            search_data = mm[insns_off : insns_off + 500]
            pattern = b"\x1e\x00\x38\x01"

            match_idx = search_data.find(pattern)

            if match_idx != -1:
                if_insn_addr = insns_off + match_idx + 2
                patch_addr = if_insn_addr + 2

                if verbose:
                    print(f"[+] Located if-eqz instruction at {hex(if_insn_addr)}")
                    print(f"[+] Patch target address (offset byte): {hex(patch_addr)}")

                tail_data = mm[if_insn_addr : if_insn_addr + 300]
                rv_idx = tail_data.find(b"\x0e\x00")

                if rv_idx != -1:
                    target_rv_addr = if_insn_addr + rv_idx
                    dist_bytes = target_rv_addr - if_insn_addr
                    new_offset = dist_bytes // 2

                    if verbose:
                        print(f"[*] Target return-void address: {hex(target_rv_addr)}")
                        print(
                            f"[*] Calculated new jump value: {hex(new_offset)}"
                        )

                    old_value = mm[patch_addr]
                    mm[patch_addr] = new_offset

                    if verbose:
                        print(
                            f"[*] Patching {hex(patch_addr)}: {hex(old_value)} -> {hex(new_offset)}"
                        )
                    print("[+] Patch applied successfully!")
                else:
                    print(
                        "[-] Error: Could not find return-void instruction to calculate offset",
                        file=sys.stderr,
                    )
                    return False
            else:
                print(
                    "[-] Error: Method found but expected bytecode pattern not detected",
                    file=sys.stderr,
                )
                return False
        else:
            print(
                "[-] Error: Static analysis failed - could not locate specified method. Verify class name is correct.",
                file=sys.stderr,
            )
            return False

    return True


def main():
    parser = argparse.ArgumentParser(
        description="Automatically locate and patch method offsets in DEX files.",
        epilog="Example: python autopatchdex.py -f classes.dex -c 'Lcom/android/server/am/ActivityManagerService;' -m addPackageDependency",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-f",
        "--file",
        default="classes.dex",
        help="Path to the DEX file (default: %(default)s)",
    )
    parser.add_argument(
        "-c",
        "--class",
        dest="class_arg",
        default="Lcom/android/server/am/ActivityManagerService;",
        help="Full class name in DEX format",
    )
    parser.add_argument(
        "-m",
        "--method",
        default="addPackageDependency",
        help="Method name to locate and patch",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Enable verbose output"
    )
    parser.add_argument("--version", action="version", version="%(prog)s 1.0.0")

    args = parser.parse_args()

    success = patch_dex_method(
        filename=args.file,
        class_name=args.class_arg,
        method_name=args.method,
        verbose=args.verbose,
    )

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
