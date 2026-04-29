#!/usr/bin/env python3
"""
JAR File Extractor & Updater

A utility to extract and update specific files within JAR (Java Archive) files
while preserving original ZipInfo metadata such as compression method, permissions,
and timestamps.

This tool provides two operations:
- Extract: Pull a file from a JAR archive to the local filesystem
- Update: Replace a file within a JAR archive with a local file, keeping original metadata

Usage:
    python packtools.py (-x | -u) -j JAR_PATH -p INNER_PATH -f FILE_PATH

Options:
    -x, --extract         Extract a file from JAR to local filesystem
    -u, --update          Update a file in JAR with local file content
    -j, --jar PATH        Path to the target JAR file
    -p, --path PATH        Relative path of the file inside the JAR
    -f, --file PATH       Local file path (destination for extract, source for update)

Example:
    Extract a file:
        python packtools.py -x -j app.jar -p com/example/Config.xml -f ./Config.xml

    Update a file:
        python packtools.py -u -j app.jar -p com/example/Config.xml -f ./Config.xml

License: MIT
"""

import argparse
import os
import shutil
import sys
import zipfile


def extract_file(jar_path: str, inner_path: str, local_path: str) -> None:
    """
    Extract a file from a JAR archive to the local filesystem.

    Args:
        jar_path: Path to the source JAR file.
        inner_path: Relative path of the file inside the JAR archive.
        local_path: Destination path on the local filesystem.
    """
    if not os.path.exists(jar_path):
        print(f"[-] Error: JAR file not found -> {jar_path}", file=sys.stderr)
        sys.exit(1)

    try:
        with zipfile.ZipFile(jar_path, "r") as zf:
            if inner_path not in zf.namelist():
                print(
                    f"[-] Error: File not found in JAR -> {inner_path}", file=sys.stderr
                )
                sys.exit(1)

            content = zf.read(inner_path)

            os.makedirs(os.path.dirname(os.path.abspath(local_path)), exist_ok=True)

            with open(local_path, "wb") as f:
                f.write(content)

            print(f"[+] Extracted: {inner_path} -> {local_path}")

    except zipfile.BadZipFile:
        print(f"[-] Error: {jar_path} is not a valid ZIP/JAR file", file=sys.stderr)
        sys.exit(1)


def update_file(jar_path: str, inner_path: str, local_path: str) -> None:
    """
    Update a file inside a JAR archive with a local file, preserving original metadata.

    This function reads the target entry's ZipInfo from the original JAR and uses it
    to write the new content. This ensures that all original metadata (compression
    algorithm, permissions, timestamps) is preserved while replacing the content.

    Args:
        jar_path: Path to the target JAR file.
        inner_path: Relative path of the file inside the JAR archive to replace.
        local_path: Source path of the local file to replace the JAR entry.
    """
    if not os.path.exists(jar_path):
        print(f"[-] Error: JAR file not found -> {jar_path}", file=sys.stderr)
        sys.exit(1)

    if not os.path.exists(local_path):
        print(f"[-] Error: Local file not found -> {local_path}", file=sys.stderr)
        sys.exit(1)

    temp_jar_path = jar_path + ".tmp"
    file_replaced = False

    try:
        with (
            zipfile.ZipFile(jar_path, "r") as zf_in,
            zipfile.ZipFile(temp_jar_path, "w") as zf_out,
        ):
            if inner_path not in zf_in.namelist():
                print(
                    f"[-] Error: File not found in original JAR -> {inner_path}",
                    file=sys.stderr,
                )
                os.remove(temp_jar_path)
                sys.exit(1)

            for item in zf_in.infolist():
                if item.filename == inner_path:
                    with open(local_path, "rb") as f:
                        new_content = f.read()

                    zf_out.writestr(item, new_content)
                    file_replaced = True
                else:
                    zf_out.writestr(item, zf_in.read(item.filename))

        if file_replaced:
            shutil.move(temp_jar_path, jar_path)
            print(
                f"[+] Updated: {local_path} -> {jar_path}:{inner_path} (metadata preserved)"
            )

    except Exception as e:
        if os.path.exists(temp_jar_path):
            os.remove(temp_jar_path)
        print(f"[-] Error during packing: {e}", file=sys.stderr)
        sys.exit(1)


def main() -> None:
    """Main entry point for the JAR file extractor and updater utility."""
    parser = argparse.ArgumentParser(
        description="Extract and update files in JAR archives while preserving metadata.",
        epilog="Example: python packtools.py -x -j app.jar -p com/example/Config.xml -f ./Config.xml",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "-x",
        "--extract",
        action="store_true",
        help="Extract a file from JAR to local filesystem",
    )
    group.add_argument(
        "-u",
        "--update",
        action="store_true",
        help="Update a file in JAR with local file content",
    )

    parser.add_argument(
        "-j", "--jar", required=True, help="Path to the target JAR file"
    )
    parser.add_argument(
        "-p",
        "--path",
        required=True,
        help="Relative path of the file inside the JAR archive",
    )
    parser.add_argument(
        "-f",
        "--file",
        required=True,
        help="Local file path (destination for extract, source for update)",
    )
    parser.add_argument("-v", "--version", action="version", version="%(prog)s 1.0.0")

    args = parser.parse_args()

    if args.extract:
        extract_file(args.jar, args.path, args.file)
    elif args.update:
        update_file(args.jar, args.path, args.file)


if __name__ == "__main__":
    main()
