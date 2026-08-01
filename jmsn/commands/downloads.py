"""Read-only Downloads folder intelligence."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
from pathlib import Path
import shutil

from ..core import confirm, unique_destination

CATEGORIES = ("art", "website", "work", "financial", "screenshots", "videos", "installers", "archives", "documents", "other")
KEYWORDS = {
    "screenshots": ("screenshot", "screen shot"),
    "art": ("art circle", "circle project", "jmsn art", "study", "canvas", "procreate", "illustration", "painting", "farm_"),
    "website": ("website", "site", "jmsn.art", "html", "css", "favicon", "sitemap", "wordpress", "shopify", "web export"),
    "financial": ("invoice", "receipt", "statement", "tax", "bank", "budget", "finance", "payment", "w-2", "1099"),
    "work": ("rural", "site model", "assessor", "appraisal", "parcel", "valuation", "cama", "county", "comparable", "sales data"),
}
EXTENSIONS = {
    "art": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".tif", ".tiff", ".svg", ".psd", ".ai", ".procreate"},
    "videos": {".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm"},
    "installers": {".dmg", ".pkg", ".msi", ".exe", ".app"},
    "archives": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"},
    "documents": {".pdf", ".doc", ".docx", ".pages", ".txt", ".rtf", ".xlsx", ".xls", ".csv", ".numbers", ".ppt", ".pptx"},
}


def files_in(folder: Path) -> list[Path]:
    return sorted((path for path in folder.iterdir() if path.is_file() and not path.name.startswith(".")), key=lambda path: path.name.lower())


def categorize(path: Path) -> str:
    name = path.name.lower()
    # Specific personal-work markers must win over the broad word "site".
    for category in ("screenshots", "art", "work", "financial", "website"):
        if any(term in name for term in KEYWORDS[category]): return category
    for category, extensions in EXTENSIONS.items():
        if path.suffix.lower() in extensions: return category
    return "other"


def digest(path: Path) -> str:
    hashed = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            hashed.update(chunk)
    return hashed.hexdigest()


def duplicate_groups(files: list[Path]) -> list[list[Path]]:
    by_size: dict[int, list[Path]] = defaultdict(list)
    for path in files:
        try: by_size[path.stat().st_size].append(path)
        except OSError: pass
    matches = []
    for group in by_size.values():
        if len(group) < 2: continue
        by_hash: dict[str, list[Path]] = defaultdict(list)
        for path in group:
            try: by_hash[digest(path)].append(path)
            except OSError: pass
        matches.extend(group for group in by_hash.values() if len(group) > 1)
    return matches


def size_text(size: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB": return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size} B"


def run(args: argparse.Namespace) -> int:
    folder = args.path.expanduser()
    if not folder.is_dir():
        print(f"Downloads folder not found: {folder}")
        return 1
    files = files_in(folder)
    if args.action == "clean":
        return preview_cleanup(files, folder, args)
    counts = Counter(categorize(path) for path in files)
    duplicates = duplicate_groups(files)
    print("\nJMSN · Downloads Analysis\n─────────────────────────")
    print(f"Folder: {folder}\n")
    for category in CATEGORIES: print(f"{category.title():<14} {counts[category]}")
    if files:
        print("\nLargest files")
        for path in sorted(files, key=lambda item: item.stat().st_size, reverse=True)[:args.largest]:
            print(f"{size_text(path.stat().st_size):>10}  {path.name}")
    print(f"\nLikely duplicate groups: {len(duplicates)}")
    for group in duplicates: print(f"  {size_text(group[0].stat().st_size)}  " + " = ".join(path.name for path in group))
    print("\nNo files were moved or changed.")
    return 0


def preview_cleanup(files: list[Path], folder: Path, args: argparse.Namespace) -> int:
    destinations = {
        "art": "Art", "website": "Website", "work": "Work", "financial": "Financial",
        "screenshots": "Screenshots", "videos": "Videos", "installers": "Installers",
        "archives": "Archives", "documents": "Documents", "other": "Review",
    }
    plan = [(path, destinations[categorize(path)]) for path in files]
    print("\nJMSN · Downloads Cleanup Preview\n────────────────────────────────")
    print(f"Folder: {folder}\n")
    if not plan:
        print("Nothing to organize.")
        return 0
    for path, destination in plan:
        print(f"{path.name}  →  {destination}/")
    if args.dry_run:
        print("\nPreview only. No files moved.")
        return 0
    if not confirm("\nMove these files?", args.yes):
        print("Cancelled. No files moved.")
        return 0
    for path, destination_name in plan:
        destination = folder / destination_name
        shutil.move(str(path), str(unique_destination(destination, path.name)))
        print(f"Moved: {path.name}")
    print("\nDone.")
    return 0
