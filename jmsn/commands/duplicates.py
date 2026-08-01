"""Read-only duplicate-file review."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil

from ..core import confirm, unique_destination
from .downloads import duplicate_groups, size_text


def files_under(folder: Path) -> list[Path]:
    return sorted(
        (path for path in folder.rglob("*") if path.is_file() and not any(part.startswith(".") for part in path.relative_to(folder).parts)),
        key=lambda path: str(path).lower(),
    )


def run(args: argparse.Namespace) -> int:
    folder = args.path.expanduser()
    if not folder.is_dir():
        print(f"Folder not found: {folder}")
        return 1
    groups = duplicate_groups(files_under(folder))
    if args.action == "trash":
        return move_duplicates_to_trash(args, folder, groups)
    reclaimable = sum((len(group) - 1) * group[0].stat().st_size for group in groups)
    print("\nJMSN · Duplicate Review\n───────────────────────")
    print(f"Folder: {folder}\n")
    if not groups:
        print("No exact duplicate files found.")
        print("\nNo files were changed.")
        return 0
    print(f"Exact duplicate groups: {len(groups)}")
    print(f"Possible space to recover: {size_text(reclaimable)}")
    for number, group in enumerate(groups, start=1):
        size = size_text(group[0].stat().st_size)
        print(f"\n{number}. {size}")
        for path in group:
            print(f"   {path.relative_to(folder)}")
    print("\nReview only. No files were changed.")
    return 0


def move_duplicates_to_trash(args: argparse.Namespace, folder: Path, groups: list[list[Path]]) -> int:
    if not args.files:
        print("Choose at least one duplicate file to move to Trash.")
        return 1
    root = folder.resolve()
    valid = {path.resolve() for group in groups for path in group}
    targets = []
    for item in args.files:
        candidate = (root / item).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            print(f"Not inside the selected folder: {item}")
            return 1
        if candidate not in valid:
            print(f"Not a currently confirmed duplicate: {item}")
            return 1
        targets.append(candidate)
    if len(set(targets)) != len(targets):
        print("Each file may be listed only once.")
        return 1
    print("\nJMSN · Move Duplicates to Trash\n───────────────────────────────")
    for target in targets:
        print(f"Trash: {target.relative_to(root)}")
    if not confirm("\nMove these files to Trash?", args.yes):
        print("Cancelled. No files moved.")
        return 0
    trash = Path.home() / ".Trash"
    for target in targets:
        destination = unique_destination(trash, target.name)
        shutil.move(str(target), str(destination))
        print(f"Trashed: {target.name}")
    print("\nDone. These files remain recoverable in Trash.")
    return 0
