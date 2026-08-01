"""Compact, read-only JMSN health check."""
from __future__ import annotations

import argparse
import re
from pathlib import Path
from urllib.parse import unquote

from ..core import HOME, find_repo, git_changes
from .clean import build_cleanup_plan
from .downloads import size_text
from .website import standalone_pages


def run(args: argparse.Namespace) -> int:
    downloads = HOME / "Downloads"
    loose = len([path for path in downloads.iterdir() if path.is_file() and not path.name.startswith(".")]) if downloads.is_dir() else 0
    repo = find_repo()
    changes = git_changes(repo) if repo else None
    missing = set()
    largest = None
    if repo:
        images = [path for path in (repo / "images").rglob("*") if path.is_file()] if (repo / "images").is_dir() else []
        if images:
            largest = max(images, key=lambda path: path.stat().st_size)
        for page in standalone_pages(repo):
            text = page.read_text(encoding="utf-8", errors="ignore")
            for value in re.findall(r'(?:href|src)=["\']([^"\']+)["\']', text, re.I):
                if value.startswith(("#", "mailto:", "tel:", "javascript:", "data:", "http://", "https://", "//")):
                    continue
                clean = unquote(value.split("#", 1)[0].split("?", 1)[0])
                if not clean:
                    continue
                target = repo / clean.lstrip("/") if clean.startswith("/") else page.parent / clean
                if clean == "/": target = repo / "index.html"
                if not target.exists(): missing.add(value)
    print("\nJMSN · Health Check\n───────────────────")
    desktop = len(build_cleanup_plan())
    print(f"{'⚠' if desktop else '✓'} Desktop: {desktop} file(s) ready to organize" if desktop else "✓ Desktop: clear")
    print(f"{'⚠' if loose else '✓'} Downloads: {loose} loose file(s)" if loose else "✓ Downloads: organized")
    if not repo: print("⚠ Website: repository not found")
    elif changes is None: print("⚠ Website: Git status unavailable")
    elif changes: print(f"⚠ Website: {len(changes)} uncommitted change(s)")
    else: print("✓ Website: Git clean")
    if repo: print(f"{'⚠' if missing else '✓'} Local links: {len(missing)} missing asset(s)/page(s)" if missing else "✓ Local links: clear")
    if largest and repo: print(f"• Largest image: {largest.relative_to(repo)} ({size_text(largest.stat().st_size)})")
    print("\nRead-only check. Nothing was changed.")
    return 0
