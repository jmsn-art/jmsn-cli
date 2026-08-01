"""Read-only large-file review."""
from __future__ import annotations

import argparse
from pathlib import Path

from .downloads import size_text
from .duplicates import files_under


def run(args: argparse.Namespace) -> int:
    folder = args.path.expanduser()
    if not folder.is_dir():
        print(f"Folder not found: {folder}")
        return 1
    root = folder.resolve()
    sized = []
    for path in files_under(root):
        try:
            sized.append((path.stat().st_size, path))
        except OSError:
            continue
    print("\nJMSN · Largest Files\n────────────────────")
    print(f"Folder: {root}\n")
    if not sized:
        print("No files found.")
        return 0
    for size, path in sorted(sized, reverse=True, key=lambda item: item[0])[:args.count]:
        print(f"{size_text(size):>10}  {path.relative_to(root)}")
    print("\nReview only. No files were changed.")
    return 0
