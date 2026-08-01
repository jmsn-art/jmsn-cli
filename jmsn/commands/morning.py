"""A calm, read-only JMSN daily check-in."""
from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path

from ..core import HOME, find_repo, git_changes
from .clean import build_cleanup_plan


def greeting() -> str:
    hour = dt.datetime.now().hour
    if hour < 12:
        return "Good morning"
    if hour < 18:
        return "Good afternoon"
    return "Good evening"


def run(args: argparse.Namespace) -> int:
    downloads = HOME / "Downloads"
    loose_downloads = []
    category_folders = []
    if downloads.is_dir():
        for path in downloads.iterdir():
            if path.name.startswith("."):
                continue
            if path.is_file():
                loose_downloads.append(path)
            elif path.is_dir():
                category_folders.append(path)
    desktop_items = len(build_cleanup_plan())
    repository = find_repo()
    changes = git_changes(repository) if repository else None
    print(f"\n{greeting()}, Jameson.\n\nJMSN · Daily Check-in\n────────────────────")
    print(f"Desktop      {desktop_items} file(s) ready to organize" if desktop_items else "Desktop      clear")
    if loose_downloads:
        print(f"Downloads   {len(loose_downloads)} loose file(s); {len(category_folders)} folder(s)")
    else:
        print(f"Downloads   organized in {len(category_folders)} folder(s)")
    if not repository:
        print("Website     repository not found")
    elif changes is None:
        print("Website     Git status unavailable")
    elif changes:
        print(f"Website     {len(changes)} uncommitted change(s)")
    else:
        print("Website     Git clean")
    if desktop_items:
        suggestion = "jmsn clean --dry-run"
    elif loose_downloads:
        suggestion = "jmsn downloads clean --dry-run"
    elif changes:
        suggestion = "jmsn publish"
    else:
        suggestion = "jmsn website"
    print(f"\nSuggested next step:\n{suggestion}\n\nRead-only check. Nothing was changed.")
    return 0
