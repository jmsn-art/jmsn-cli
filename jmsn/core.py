from __future__ import annotations

import datetime as dt
from pathlib import Path
import subprocess

HOME = Path.home()
DESKTOP = HOME / "Desktop"
SITES = HOME / "Sites"


def confirm(message: str, yes: bool) -> bool:
    return yes or input(f"{message} [y/N] ").strip().lower() in {"y", "yes"}


def unique_destination(folder: Path, name: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / name
    if not destination.exists():
        return destination
    source = Path(name)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    return folder / f"{source.stem}-{stamp}{source.suffix}"


def find_repo() -> Path | None:
    for path in (Path.cwd(), SITES / "jmsn.art", SITES / "jmsn-art", HOME / "jmsn.art"):
        if (path / ".git").exists():
            return path
    return None


def git_changes(repository: Path) -> list[str] | None:
    result = subprocess.run(["git", "status", "--short"], cwd=repository, text=True, capture_output=True)
    return result.stdout.splitlines() if result.returncode == 0 else None
