#!/usr/bin/env python3
"""
JAR Patcher

A utility to automatically patch DEX files within JAR archives. This tool
extracts the classes.dex from a JAR, applies autopatch, fixes checksums, and
updates the JAR in place (or to a specified output path).

Usage:
    python patcher.py -j INPUT_JAR [-o OUTPUT_JAR]

Options:
    -j, --jar PATH        Path to the input JAR file (required)
    -o, --output PATH     Path to the output JAR file (optional, patches in place if not specified)

Example:
    Patch in place:
        python patcher.py -j app.jar

    Patch to a new file:
        python patcher.py -j app.jar -o patched_app.jar

License: MIT
"""

import argparse
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
from tools.packtools import extract_file, update_file
from tools.autopatchdex import patch_dex_method
from tools.fixchecksum import fix_dex


def main() -> None:
    """Main entry point for the JAR patcher utility."""
    parser = argparse.ArgumentParser(
        description="Automatically patch DEX files within JAR archives.",
        epilog="Example: python patcher.py -j app.jar -o patched_app.jar",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "-j",
        "--jar",
        required=True,
        help="Path to the input JAR file",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Path to the output JAR file (optional, patches in place if not specified)",
    )
    parser.add_argument(
        "-d", "--debug", action="store_true", help="Enable debug output"
    )
    parser.add_argument("--version", action="version", version="%(prog)s 1.0.0")

    args = parser.parse_args()

    jar_path = os.path.abspath(args.jar)
    if not os.path.exists(jar_path):
        print(f"[-] Error: JAR file not found -> {jar_path}", file=sys.stderr)
        sys.exit(1)

    if args.debug:
        print(f"[*] Debug: Input JAR = {jar_path}")

    tmp_dir = tempfile.mkdtemp(prefix="patcher_")
    tmp_dex = os.path.join(tmp_dir, "classes.dex")

    try:
        if args.debug:
            print(f"[*] Debug: Working directory = {tmp_dir}")

        if args.output:
            output_jar = os.path.abspath(args.output)
            if args.debug:
                print(f"[*] Debug: Output JAR = {output_jar}")
            shutil.copy(jar_path, output_jar)
            target_jar = output_jar
        else:
            target_jar = jar_path

        print("[*] Step 1: Extracting classes.dex from JAR...")
        extract_file(jar_path, "classes.dex", tmp_dex)
        print("[+] Extracted classes.dex")

        print("[*] Step 2: Auto-patching DEX file...")
        success = patch_dex_method(
            tmp_dex,
            "Lcom/android/server/am/ActivityManagerService;",
            "addPackageDependency",
            verbose=True
        )
        if not success:
            print(f"[-] Error: Auto-patch failed", file=sys.stderr)
            sys.exit(1)

        print("[*] Step 3: Fixing DEX checksum...")
        success = fix_dex(tmp_dex, verbose=True)
        if not success:
            print(f"[-] Error: Checksum fix failed", file=sys.stderr)
            sys.exit(1)

        print("[*] Step 4: Updating JAR with patched classes.dex...")
        update_file(target_jar, "classes.dex", tmp_dex)
        print("[+] Updated JAR with patched classes.dex")

        print(f"[+] Patching completed successfully!")
        if args.output:
            print(f"[+] Output written to: {output_jar}")
        else:
            print(f"[+] Patched in place: {jar_path}")

    finally:
        if os.path.exists(tmp_dir):
            shutil.rmtree(tmp_dir)


if __name__ == "__main__":
    main()
