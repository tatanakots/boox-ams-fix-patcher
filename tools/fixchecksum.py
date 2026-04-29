#!/usr/bin/env python3
"""
DEX File Checksum Fixer

A utility to fix corrupted DEX (Dalvik Executable) files by recalculating
and restoring the SHA-1 signature and Adler-32 checksum values.

DEX files contain a header with the following structure:
- Offset 0-7:   Magic number
- Offset 8-11:  Checksum (Adler-32)
- Offset 12-31: Signature (SHA-1)
- Offset 32+:   Data

Usage:
    python fix_dex_checksum.py <dex_file>

License: MIT
"""

import hashlib
import zlib
import struct
import sys
import os
import argparse


def fix_dex(filename: str, verbose: bool = True) -> bool:
    """
    Fix the SHA-1 signature and Adler-32 checksum of a DEX file.
    
    Args:
        filename: Path to the DEX file to fix.
        verbose: If True, print detailed progress information.
    
    Returns:
        True if the file was successfully fixed, False otherwise.
    """
    if not os.path.exists(filename):
        print(f"[-] Error: File not found '{filename}'", file=sys.stderr)
        return False

    if verbose:
        print(f"[*] Processing: {filename}")
    
    with open(filename, 'rb') as f:
        data = bytearray(f.read())

    # 1. Recalculate and fix Signature (SHA-1)
    # The signature field is at offset 12-31, computed from offset 32 to end of file
    sha1 = hashlib.sha1(data[32:]).digest()
    data[12:32] = sha1
    if verbose:
        print(f"[+] New Signature (SHA-1): {sha1.hex()}")

    # 2. Recalculate and fix Checksum (Adler-32)
    # The checksum field is at offset 8-11, computed from offset 12 to end of file
    # Use zlib.adler32() with 0xffffffff mask to ensure unsigned 32-bit result
    adler32 = zlib.adler32(data[12:]) & 0xffffffff
    # Pack in little-endian format (<L)
    data[8:12] = struct.pack('<L', adler32)
    if verbose:
        print(f"[+] New Checksum (Adler-32): {hex(adler32)}")

    # 3. Write back to file
    with open(filename, 'wb') as f:
        f.write(data)
    
    print(f"[!] Done! The DEX file should now be loadable by the system.")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Fix corrupted DEX files by recalculating SHA-1 signature and Adler-32 checksum.",
        epilog="Example: python fix_dex_checksum.py framework.dex",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument('dex_file', help="Path to the DEX file to fix")
    parser.add_argument('-q', '--quiet', action='store_true', 
                        help="Suppress verbose output")
    parser.add_argument('-v', '--version', action='version', version='%(prog)s 1.0.0')
    
    args = parser.parse_args()
    
    success = fix_dex(args.dex_file, verbose=not args.quiet)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()