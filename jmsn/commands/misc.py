from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path
import re
import shutil
import subprocess

from ..core import DESKTOP, HOME, SITES, confirm, find_repo, git_changes, unique_destination
from .clean import build_cleanup_plan


ART_FOLDERS = ("Source", "Working", "Exports", "Web")
ART_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".heic", ".tif", ".tiff"}


def art_project(root: Path, name: str | None) -> Path | None:
    """Return an Art Circle project only when its name stays inside the root."""
    if not name:
        return None
    project = (root / name).resolve()
    try:
        project.relative_to(root.resolve())
    except ValueError:
        return None
    return project


def file_size(size: int) -> str:
    units = ("B", "KB", "MB", "GB")
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} {unit}"
        value /= 1024
    return f"{value:.1f} GB"


def status(args: argparse.Namespace) -> int:
    print("\nJMSN · Status\n─────────────")
    print(f"Desktop files ready to organize: {len(build_cleanup_plan())}")
    repo = find_repo()
    if not repo:
        print("Website repository: not found")
        return 0
    print(f"Website repository: {repo}")
    changes = git_changes(repo)
    if changes is None:
        print("Git status unavailable.")
        return 1
    print(f"Git changes: {len(changes)}")
    for change in changes[:12]: print(f"  {change}")
    return 0


def publish(args: argparse.Namespace) -> int:
    repo = find_repo()
    if not repo:
        print("Could not find the jmsn.art Git repository.")
        return 1
    branch_result = subprocess.run(["git", "branch", "--show-current"], cwd=repo, text=True, capture_output=True)
    branch = branch_result.stdout.strip() if branch_result.returncode == 0 else ""
    if branch and branch not in {"main", "master"}:
        print(f"You are on branch: {branch}")
        print("This will push a feature branch, not update the live site directly.")
        if not confirm("Continue publishing this branch?", args.yes):
            print("Cancelled.")
            return 0
    changes = git_changes(repo)
    if changes is None:
        print("Git is unavailable.")
        return 1
    if not changes:
        print("Nothing to publish.")
        return 0
    print("\n".join(changes))
    message = args.message or f"Update site {dt.datetime.now():%Y-%m-%d %H:%M}"
    if not confirm(f'Commit and push as "{message}"?', args.yes):
        print("Cancelled.")
        return 0
    for command in (["git", "add", "-A"], ["git", "commit", "-m", message], ["git", "push"]):
        completed = subprocess.run(command, cwd=repo)
        if completed.returncode:
            print("Stopped because a Git command failed.")
            return completed.returncode
    print("Published.")
    return 0


def art(args: argparse.Namespace) -> int:
    if args.status:
        return art_status(args)
    if args.first == "show":
        return art_show(args)
    if args.first == "export":
        return art_export(args)
    if args.first == "ready":
        return art_ready(args)
    if args.first == "describe":
        return art_describe(args)
    if args.first == "import":
        return art_import(args)
    title = args.first or dt.datetime.now().strftime("Study-%Y-%m-%d")
    safe = "".join(char if char.isalnum() or char in " -_." else "-" for char in title).strip()
    project = HOME / "Pictures" / "Art Circle" / safe
    if project.exists():
        print(f"Already exists: {project}")
        return 1
    if not confirm(f"Create {project}?", args.yes):
        print("Cancelled.")
        return 0
    for folder in ART_FOLDERS: (project / folder).mkdir(parents=True, exist_ok=True)
    (project / "README.txt").write_text(
        f"ART CIRCLE PROJECT\n\nTitle: {title}\nCreated: {dt.datetime.now():%Y-%m-%d %H:%M}\n\n"
        "Website title:\nWebsite description:\nAlt text:\n\nNotes:\n",
        encoding="utf-8",
    )
    print(f"Created: {project}")
    return 0


def export_destination(web_folder: Path, source: Path, label: str) -> Path:
    suffix = ".jpg" if source.suffix.lower() == ".heic" else source.suffix.lower()
    return web_folder / f"{source.stem}-{label}{suffix}"


def art_export(args: argparse.Namespace) -> int:
    if not args.source:
        print('Usage: jmsn art export "Project Title" --dry-run')
        return 1
    root = HOME / "Pictures" / "Art Circle"
    project = art_project(root, args.source)
    if project is None or not project.is_dir():
        print(f"Art Circle project not found: {args.source}")
        return 1
    source_folder = project / "Source"
    web_folder = project / "Web"
    sources = sorted((path for path in source_folder.rglob("*") if path.is_file() and path.suffix.lower() in ART_IMAGE_EXTENSIONS), key=lambda path: path.name.lower())
    if not sources:
        print(f"No supported artwork found in: {source_folder}")
        return 0
    planned = [(source, export_destination(web_folder, source, "web"), args.web_pixels) for source in sources]
    planned += [(source, export_destination(web_folder, source, "thumbnail"), args.thumbnail_pixels) for source in sources]
    new_exports = [(source, destination, pixels) for source, destination, pixels in planned if not destination.exists()]

    print("\nJMSN · Art Export Preview\n─────────────────────────")
    print(f"Project: {project.name}")
    for source, destination, pixels in planned:
        status = "already exists" if destination.exists() else f"max {pixels}px"
        print(f"{source.name}  →  Web/{destination.name} ({status})")
    if not new_exports:
        print("\nAll web exports already exist. No files were changed.")
        return 0
    if args.dry_run:
        print("\nPreview only. Source artwork stays unchanged.")
        return 0
    if not confirm("\nCreate these web-ready copies?", args.yes):
        print("Cancelled. No files created.")
        return 0
    web_folder.mkdir(parents=True, exist_ok=True)
    failures = 0
    for source, destination, pixels in new_exports:
        command = ["sips"]
        if source.suffix.lower() == ".heic":
            command += ["-s", "format", "jpeg"]
        command += ["--resampleHeightWidthMax", str(pixels), str(source), "--out", str(destination)]
        result = subprocess.run(command, text=True, capture_output=True)
        if result.returncode:
            failures += 1
            print(f"Could not export: {source.name}")
        else:
            print(f"Created: {destination}")
    if failures:
        print(f"\nFinished with {failures} export error(s). Source artwork was not changed.")
        return 1
    print("\nWeb-ready copies created. Source artwork was not changed.")
    return 0


def project_notes(project: Path) -> dict[str, str]:
    readme = project / "README.txt"
    if not readme.is_file():
        return {}
    return {
        key.strip().lower(): value.strip()
        for key, value in re.findall(r"^([^:\n]+):[ \t]*(.*)$", readme.read_text(encoding="utf-8", errors="replace"), re.MULTILINE)
    }


def update_note(text: str, label: str, value: str) -> str:
    line = f"{label}: {value}"
    pattern = rf"^{re.escape(label)}:.*$"
    if re.search(pattern, text, re.MULTILINE):
        return re.sub(pattern, line, text, flags=re.MULTILINE)
    marker = "\nNotes:"
    if marker in text:
        return text.replace(marker, f"\n{line}{marker}", 1)
    return text.rstrip() + f"\n{line}\n"


def art_describe(args: argparse.Namespace) -> int:
    if not args.source:
        print('Usage: jmsn art describe "Project Title"')
        return 1
    root = HOME / "Pictures" / "Art Circle"
    project = art_project(root, args.source)
    if project is None or not project.is_dir():
        print(f"Art Circle project not found: {args.source}")
        return 1
    readme = project / "README.txt"
    original = readme.read_text(encoding="utf-8", errors="replace") if readme.is_file() else "ART CIRCLE PROJECT\n\nNotes:\n"
    notes = project_notes(project)
    current_title = notes.get("website title") or notes.get("title", project.name)
    current_description = notes.get("website description", "")
    current_alt = notes.get("alt text", "")
    if args.title is None and args.description is None and args.alt_text is None:
        print("\nJMSN · Art Website Details\n──────────────────────────")
        print("Press Return to keep an existing value.\n")
        title = input(f"Website title [{current_title}]: ").strip() or current_title
        description = input(f"Website description [{current_description}]: ").strip() or current_description
        alt_text = input(f"Alt text [{current_alt}]: ").strip() or current_alt
    else:
        title = args.title if args.title is not None else current_title
        description = args.description if args.description is not None else current_description
        alt_text = args.alt_text if args.alt_text is not None else current_alt
    updated = update_note(original, "Website title", title)
    updated = update_note(updated, "Website description", description)
    updated = update_note(updated, "Alt text", alt_text)
    print("\nJMSN · Art Website Details\n──────────────────────────")
    print(f"Project: {project.name}\n")
    print(f"Website title: {title or '—'}")
    print(f"Website description: {description or '—'}")
    print(f"Alt text: {alt_text or '—'}")
    if args.dry_run:
        print("\nPreview only. Project notes were not changed.")
        return 0
    if not confirm("\nSave these details to the project notes?", args.yes):
        print("Cancelled. Project notes were not changed.")
        return 0
    readme.write_text(updated, encoding="utf-8")
    print(f"\nSaved: {readme}")
    return 0


def art_ready(args: argparse.Namespace) -> int:
    if not args.source:
        print('Usage: jmsn art ready "Project Title"')
        return 1
    root = HOME / "Pictures" / "Art Circle"
    project = art_project(root, args.source)
    if project is None or not project.is_dir():
        print(f"Art Circle project not found: {args.source}")
        return 1
    source_folder = project / "Source"
    web_folder = project / "Web"
    sources = sorted(path for path in source_folder.rglob("*") if path.is_file() and path.suffix.lower() in ART_IMAGE_EXTENSIONS) if source_folder.is_dir() else []
    missing_web = [source for source in sources if not export_destination(web_folder, source, "web").is_file()]
    missing_thumbnails = [source for source in sources if not export_destination(web_folder, source, "thumbnail").is_file()]
    notes = project_notes(project)
    title = notes.get("website title") or notes.get("title", "")
    description = notes.get("website description", "")
    alt_text = notes.get("alt text", "")
    checks = [
        (bool(sources), "Source artwork", f"{len(sources)} image(s)" if sources else "add an image with jmsn art import"),
        (not missing_web and bool(sources), "Web export", "ready" if not missing_web and sources else f"{len(missing_web)} missing"),
        (not missing_thumbnails and bool(sources), "Thumbnail", "ready" if not missing_thumbnails and sources else f"{len(missing_thumbnails)} missing"),
        (bool(title), "Website title", title or "add Website title: to README.txt"),
        (bool(description), "Website description", description or "add Website description: to README.txt"),
        (bool(alt_text), "Alt text", alt_text or "add Alt text: to README.txt"),
    ]
    print("\nJMSN · Art Project Readiness\n────────────────────────────")
    print(f"Project: {project.name}\n")
    for complete, label, detail in checks:
        symbol = "✓" if complete else "⚠"
        print(f"{symbol} {label} — {detail}")
    complete_count = sum(complete for complete, _, _ in checks)
    print(f"\nReady: {complete_count}/{len(checks)} checks")
    if complete_count == len(checks):
        print("Project is ready for a final website review.")
    else:
        print("Read-only check. No files or website pages were changed.")
    return 0


def art_import(args: argparse.Namespace) -> int:
    if not args.source or not args.project:
        print('Usage: jmsn art import "/path/to/artwork.png" "Project Title" --dry-run')
        return 1
    source = Path(args.source).expanduser()
    root = HOME / "Pictures" / "Art Circle"
    project = art_project(root, args.project)
    if not source.is_file():
        print(f"Artwork file not found: {source}")
        return 1
    if project is None or not project.is_dir():
        print(f"Art Circle project not found: {project}")
        return 1
    destination = unique_destination(project / "Source", source.name)
    print("\nJMSN · Art Import\n─────────────────")
    print(f"Copy: {source.name}\nTo:   {destination}")
    if args.dry_run:
        print("\nPreview only. Original artwork stays where it is.")
        return 0
    if not confirm("\nCopy this artwork into the project?", args.yes):
        print("Cancelled. No files copied.")
        return 0
    shutil.copy2(source, destination)
    print(f"\nImported: {destination}")
    print("Original artwork was not moved or changed.")
    return 0


def art_show(args: argparse.Namespace) -> int:
    if not args.source:
        print('Usage: jmsn art show "Project Title"')
        return 1
    root = HOME / "Pictures" / "Art Circle"
    project = art_project(root, args.source)
    if project is None or not project.is_dir():
        print(f"Art Circle project not found: {args.source}")
        return 1

    print("\nJMSN · Art Circle Project\n──────────────────────────")
    print(f"Project: {project.name}")
    for name in ART_FOLDERS:
        folder = project / name
        files = sorted((path for path in folder.rglob("*") if path.is_file()), key=lambda path: path.name.lower()) if folder.is_dir() else []
        print(f"\n{name} — {len(files)}")
        for path in files[:args.files]:
            relative = path.relative_to(folder)
            print(f"  {relative}  ({file_size(path.stat().st_size)})")
        if len(files) > args.files:
            print(f"  … and {len(files) - args.files} more")
    print("\nRead-only check. No files were changed.")
    return 0


def art_status(args: argparse.Namespace) -> int:
    root = HOME / "Pictures" / "Art Circle"
    projects = []
    if root.is_dir():
        projects = sorted((path for path in root.iterdir() if path.is_dir()), key=lambda path: path.stat().st_mtime, reverse=True)
    print("\nJMSN · Art Circle Projects\n──────────────────────────")
    if not projects:
        print("No Art Circle projects found.")
        print("\nCreate one with: jmsn art \"Project Title\"")
        return 0
    for project in projects[:args.limit]:
        modified = dt.datetime.fromtimestamp(project.stat().st_mtime).strftime("%b %-d, %Y")
        folders = []
        for name in ART_FOLDERS:
            folder = project / name
            count = sum(1 for path in folder.rglob("*") if path.is_file()) if folder.is_dir() else 0
            folders.append(f"{name} {count}")
        print(f"{project.name}\n  {modified} · {' · '.join(folders)}")
    print("\nRead-only check. No files were changed.")
    return 0


def open_folder(args: argparse.Namespace) -> int:
    targets = {"desktop": DESKTOP, "site": find_repo() or SITES, "art": HOME / "Pictures" / "Art Circle", "work": DESKTOP / "Work"}
    target = targets[args.target]
    target.mkdir(parents=True, exist_ok=True)
    subprocess.run(["open", str(target)])
    print(f"Opened: {target}")
    return 0
