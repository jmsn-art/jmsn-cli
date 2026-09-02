from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import mimetypes
from pathlib import Path
import re
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request

from ..core import DESKTOP, HOME, SITES, confirm, find_repo, git_changes, unique_destination
from .clean import build_cleanup_plan


ART_FOLDERS = ("Source", "Working", "Exports", "Web")
ART_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".heic", ".tif", ".tiff"}
ART_REFERENCE_ROOT = HOME / "Pictures" / "Art Circle" / "References"
OPENVERSE_ENDPOINT = "https://api.openverse.org/v1/images/"
OPENVERSE_USER_AGENT = "jmsn-cli/2 (+https://jmsn.art; personal reference research)"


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
    if args.first == "publish":
        return art_publish(args)
    if args.first == "import":
        return art_import(args)
    if args.first == "references":
        return art_references(args)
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


def art_publish_data(project: Path) -> tuple[Path, str, str, str] | None:
    source_folder = project / "Source"
    web_folder = project / "Web"
    sources = sorted(path for path in source_folder.rglob("*") if path.is_file() and path.suffix.lower() in ART_IMAGE_EXTENSIONS) if source_folder.is_dir() else []
    if len(sources) != 1:
        print("Art publishing currently needs exactly one source image in the project.")
        print("Use a separate Art Circle project for each work you want to publish.")
        return None
    source = sources[0]
    web_export = export_destination(web_folder, source, "web")
    thumbnail = export_destination(web_folder, source, "thumbnail")
    notes = project_notes(project)
    title = notes.get("website title") or notes.get("title", "")
    description = notes.get("website description", "")
    alt_text = notes.get("alt text", "")
    missing = []
    if not web_export.is_file(): missing.append("web export")
    if not thumbnail.is_file(): missing.append("thumbnail")
    if not title: missing.append("website title")
    if not description: missing.append("website description")
    if not alt_text: missing.append("alt text")
    if missing:
        print("Project is not ready to publish. Missing: " + ", ".join(missing) + ".")
        print(f'Run: jmsn art ready "{project.name}"')
        return None
    return web_export, title, description, alt_text


def website_asset_name(title: str, web_export: Path) -> str:
    stem = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "artwork"
    return f"{stem}{web_export.suffix.lower()}"


def same_file_contents(first: Path, second: Path) -> bool:
    if first.stat().st_size != second.stat().st_size:
        return False
    def digest(path: Path) -> str:
        hasher = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                hasher.update(chunk)
        return hasher.hexdigest()
    return digest(first) == digest(second)


def words(number: int) -> str:
    small = {0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve", 13: "thirteen", 14: "fourteen", 15: "fifteen", 16: "sixteen", 17: "seventeen", 18: "eighteen", 19: "nineteen"}
    tens = {20: "twenty", 30: "thirty", 40: "forty", 50: "fifty", 60: "sixty", 70: "seventy", 80: "eighty", 90: "ninety"}
    if number < 20: return small[number]
    if number < 100: return tens[number // 10 * 10] + (f"-{small[number % 10]}" if number % 10 else "")
    return str(number)


def archive_update(html: str, asset_name: str, title: str) -> tuple[str, int] | None:
    match = re.search(r"(const works = \[\n)(.*?)(\n\s*\];)", html, re.DOTALL)
    if not match:
        print("Could not find the website Archive list.")
        return None
    existing = match.group(2)
    if asset_name in existing:
        print(f"The Archive already contains: {asset_name}")
        return None
    count = len(re.findall(r"\[\s*['\"][^'\"]+['\"]\s*,\s*['\"]", existing))
    new_count = count + 1
    entry = f"      [{json.dumps(asset_name)}, {json.dumps(title)}]"
    updated = html[:match.start(2)] + existing.rstrip() + ",\n" + entry + html[match.end(2):]
    updated = re.sub(r"\b\d+-work archive\b", f"{new_count}-work archive", updated)
    updated = re.sub(r"\b\d+ works\b", f"{new_count} works", updated)
    updated = re.sub(r"(?<=<p>)[A-Z][A-Za-z-]+ works from an ongoing investigation", f"{words(new_count).capitalize()} works from an ongoing investigation", updated)
    return updated, new_count


def art_publish(args: argparse.Namespace) -> int:
    if not args.source:
        print('Usage: jmsn art publish "Project Title" --dry-run')
        return 1
    root = HOME / "Pictures" / "Art Circle"
    project = art_project(root, args.source)
    if project is None or not project.is_dir():
        print(f"Art Circle project not found: {args.source}")
        return 1
    publish_data = art_publish_data(project)
    if publish_data is None:
        return 1
    web_export, title, description, alt_text = publish_data
    site = SITES / "jmsn.art"
    archive = site / "archive.html"
    images = site / "images"
    if not archive.is_file() or not images.is_dir() or not (site / ".git").is_dir():
        print(f"Could not find a complete jmsn.art website folder at: {site}")
        return 1
    asset_name = website_asset_name(title, web_export)
    destination = images / asset_name
    if destination.exists():
        print(f"Website image already exists: {destination}")
        return 1
    for image in images.iterdir():
        if image.is_file() and same_file_contents(web_export, image):
            print(f"This artwork is already in the website image collection: {image.name}")
            return 1
    archive_result = archive_update(archive.read_text(encoding="utf-8"), asset_name, title)
    if archive_result is None:
        return 1
    updated_archive, count = archive_result
    branch = f"art/{re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-') or 'artwork'}-archive"
    print("\nJMSN · Art Archive Publish Preview\n──────────────────────────────────")
    print(f"Project: {project.name}")
    print("Destination: Full Archive only")
    print(f"Image: {web_export.name}  →  images/{asset_name}")
    print(f"Title: {title}")
    print(f"Alt text: {alt_text}")
    print(f"Archive: {count - 1} works  →  {count} works")
    print(f"Review branch: {branch}")
    if args.dry_run:
        print("\nPreview only. No project files, website files, or GitHub branches were changed.")
        return 0
    if git_changes(site):
        print("The website folder has uncommitted changes. Publish those or clean the folder before using art publish.")
        return 1
    if not confirm("\nCreate a review branch and draft pull request?", args.yes):
        print("Cancelled. No website files or GitHub branches were changed.")
        return 0
    if subprocess.run(["git", "fetch", "origin"], cwd=site).returncode:
        print("Could not update the website repository from GitHub.")
        return 1
    if subprocess.run(["git", "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"], cwd=site).returncode == 0:
        print(f"A local review branch already exists: {branch}")
        return 1
    if subprocess.run(["git", "switch", "-c", branch, "origin/main"], cwd=site).returncode:
        print("Could not create the website review branch.")
        return 1
    shutil.copy2(web_export, destination)
    archive.write_text(updated_archive, encoding="utf-8")
    commands = (["git", "add", "archive.html", f"images/{asset_name}"], ["git", "commit", "-m", f"Add {title} to full archive"], ["git", "push", "-u", "origin", branch])
    for command in commands:
        if subprocess.run(command, cwd=site).returncode:
            print("Stopped because a Git command failed. Your source artwork was not changed.")
            return 1
    pr_body = f"Adds **{title}** to the full Art Circle Archive only.\n\n- Adds `images/{asset_name}`\n- Updates the Archive to {count} works\n- Homepage unchanged\n\nSource artwork remains unchanged in the Art Circle project."
    pr = subprocess.run(["gh", "pr", "create", "--draft", "--base", "main", "--head", branch, "--title", f"Add {title} to full archive", "--body", pr_body], cwd=site)
    if pr.returncode:
        print("The review branch is on GitHub, but the draft pull request was not created automatically.")
        return 1
    print("\nDraft pull request created. Review and merge it when you want to publish the artwork.")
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


def reference_slug(text: str, fallback: str = "reference") -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or fallback


def openverse_search(query: str, count: int) -> list[dict] | None:
    params = urllib.parse.urlencode({"q": query, "page_size": count})
    request = urllib.request.Request(f"{OPENVERSE_ENDPOINT}?{params}", headers={"User-Agent": OPENVERSE_USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        print(f"Could not reach Openverse: {error}")
        return None
    return payload.get("results", [])


def download_reference(result: dict, destination_folder: Path, index: int) -> tuple[Path, str] | None:
    url = result.get("url")
    title = result.get("title") or "untitled"
    if not url:
        return None
    request = urllib.request.Request(url, headers={"User-Agent": OPENVERSE_USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            data = response.read()
            content_type = response.headers.get_content_type()
    except (urllib.error.URLError, TimeoutError) as error:
        print(f"Could not download: {title} ({error})")
        return None
    ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".tif", ".tiff"}:
        ext = mimetypes.guess_extension(content_type or "") or ".jpg"
    destination = unique_destination(destination_folder, f"{index:02d}-{reference_slug(title)}{ext}")
    destination.write_bytes(data)
    creator = result.get("creator") or "unknown creator"
    license_name = (result.get("license") or "unknown").upper()
    license_version = result.get("license_version") or ""
    landing = result.get("foreign_landing_url") or url
    credit = f'{destination.name} — "{title}" by {creator} ({license_name} {license_version}) — {landing}'.strip()
    return destination, credit


def art_references(args: argparse.Namespace) -> int:
    if not args.source:
        print('Usage: jmsn art references "search terms" --dry-run')
        return 1
    query = args.source
    count = max(1, min(args.count, 20))
    if args.project_name:
        root = HOME / "Pictures" / "Art Circle"
        project = art_project(root, args.project_name)
        if project is None or not project.is_dir():
            print(f"Art Circle project not found: {args.project_name}")
            return 1
        destination_folder = project / "References"
    else:
        destination_folder = ART_REFERENCE_ROOT / reference_slug(query)

    print("\nJMSN · Art Reference Search\n────────────────────────────")
    print(f"Query: {query}")
    print("Source: Openverse (openly-licensed images only)")
    results = openverse_search(query, count)
    if results is None:
        return 1
    if not results:
        print("No results found.")
        return 0
    print(f"Found {len(results)} result(s). Would save to: {destination_folder}\n")
    for position, result in enumerate(results, start=1):
        title = result.get("title") or "untitled"
        creator = result.get("creator") or "unknown creator"
        license_name = (result.get("license") or "unknown").upper()
        print(f"{position:02d}. {title} — {creator} ({license_name})")
    if args.dry_run:
        print("\nPreview only. No files were downloaded.")
        return 0
    if not confirm(f"\nDownload these {len(results)} reference image(s)?", args.yes):
        print("Cancelled. No files downloaded.")
        return 0

    destination_folder.mkdir(parents=True, exist_ok=True)
    sources_file = destination_folder / "SOURCES.txt"
    is_first_write = not sources_file.exists()
    credits = []
    failures = 0
    for position, result in enumerate(results, start=1):
        outcome = download_reference(result, destination_folder, position)
        if outcome is None:
            failures += 1
            continue
        destination, credit = outcome
        credits.append(credit)
        print(f"Saved: {destination.name}")
    if credits:
        with sources_file.open("a", encoding="utf-8") as handle:
            if is_first_write:
                handle.write(f'Reference images for "{query}" via Openverse (openly licensed).\nKeep this file with the images for attribution.\n\n')
            handle.write("\n".join(credits) + "\n")
    if failures:
        print(f"\nFinished with {failures} download error(s).")
    print(f"\nSaved {len(credits)} reference image(s) to: {destination_folder}")
    print("Attribution details are in SOURCES.txt. Source artwork was not changed.")
    return 0 if not failures else 1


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
