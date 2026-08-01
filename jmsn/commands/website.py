"""Read-only local website health checks."""
from __future__ import annotations

import argparse
import re
from pathlib import Path
import subprocess
from urllib.parse import unquote
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ..core import confirm, find_repo, git_changes
from .downloads import size_text

METADATA = {
    "404.html": ("404 — The Art Circle Project", "The page you requested is not available. Return to The Art Circle Project by Jameson McShane."),
    "about_farm.html": ("About — Art Circle Farm", "Learn about Art Circle Farm, a field-study project by Jameson McShane."),
    "archive.html": ("Full Archive — The Art Circle Project", "Explore the full archive of The Art Circle Project by Jameson McShane."),
    "farm.html": ("Art Circle Farm — Catalog", "Explore Art Circle Farm, a catalog of imaginative rural architecture and field studies by Jameson McShane."),
    "make-halo.html": ("Make a Halo — jmsn.art", "Make your own Art Circle halo with this simple on-device creative tool."),
    "make.html": ("Make — jmsn.art", "Create with the Art Circle Project by Jameson McShane."),
    "make_your_own.html": ("Make Your Own — jmsn.art", "Make your own Art Circle study and explore the project’s visual language."),
    "nfts.html": ("NFTs — The Art Circle Project", "Explore NFT works from The Art Circle Project by Jameson McShane."),
    "pi.html": ("Pi — The Art Circle Project", "A study of pi and the circle within The Art Circle Project by Jameson McShane."),
}


def mark(ok: bool, label: str, detail: str = "") -> None:
    symbol = "✓" if ok else "⚠"
    suffix = f" — {detail}" if detail else ""
    print(f"{symbol} {label}{suffix}")


def standalone_pages(site: Path) -> list[Path]:
    """SEO metadata belongs only on complete HTML documents, not embeddable snippets."""
    pages = []
    for page in sorted(site.glob("*.html")):
        text = page.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"<head(?:\s[^>]*)?>", text, re.I):
            pages.append(page)
    return pages


def run(args: argparse.Namespace) -> int:
    site = args.path.expanduser() if args.path else find_repo()
    if not site or not site.is_dir():
        print("Website repository not found.")
        return 1
    if args.action == "fix":
        return fix_metadata(site, args)
    if args.action == "links":
        if args.link_action == "fix":
            return preview_link_fix(site, args)
        return check_links(site)
    if args.action == "images":
        return audit_images(site, args)
    if args.action == "live":
        return check_live_site(args.url)
    pages = standalone_pages(site)
    missing_titles, missing_descriptions, missing_og = [], [], []
    for page in pages:
        text = page.read_text(encoding="utf-8", errors="ignore")
        if not re.search(r"<title>.*?</title>", text, re.I | re.S): missing_titles.append(page.name)
        if not re.search(r'<meta\s+name=["\']description["\']', text, re.I): missing_descriptions.append(page.name)
        if not re.search(r'<meta\s+property=["\']og:title["\']', text, re.I): missing_og.append(page.name)
    changes = git_changes(site)
    print("\nJMSN · Website Health\n─────────────────────")
    print(f"Site: {site}\n")
    mark(bool(pages), "HTML pages", str(len(pages)))
    mark((site / "index.html").is_file(), "Homepage")
    mark((site / "404.html").is_file(), "404 page")
    mark((site / "robots.txt").is_file(), "robots.txt")
    mark((site / "sitemap.xml").is_file(), "sitemap.xml")
    mark((site / "favicon.png").is_file(), "favicon")
    mark(not missing_titles, "Page titles", ", ".join(missing_titles) if missing_titles else "all present")
    mark(not missing_descriptions, "Descriptions", ", ".join(missing_descriptions) if missing_descriptions else "all present")
    mark(not missing_og, "Open Graph titles", ", ".join(missing_og) if missing_og else "all present")
    if changes is None:
        mark(False, "Git status", "unavailable")
    else:
        mark(not changes, "Git status", "clean" if not changes else f"{len(changes)} change(s)")
    print("\nRead-only check. No website files were changed.")
    return 0


def check_live_site(url: str) -> int:
    print("\nJMSN · Live Website Check\n─────────────────────────")
    print(f"URL: {url}\n")
    try:
        request = Request(url, headers={"User-Agent": "JMSN CLI/1.1"})
        with urlopen(request, timeout=15) as response:
            status = response.status
            final_url = response.url
            content = response.read(2_000_000).decode("utf-8", errors="ignore")
    except HTTPError as error:
        print(f"⚠ Website returned HTTP {error.code}")
        return 1
    except URLError as error:
        print(f"⚠ Could not reach website: {error.reason}")
        return 1
    title = re.search(r"<title>\s*(.*?)\s*</title>", content, re.I | re.S)
    canonical = re.search(r'<link\s+rel=["\']canonical["\']\s+href=["\']([^"\']+)["\']', content, re.I)
    title_text = re.sub(r"\s+", " ", title.group(1)).strip() if title else ""
    print(f"✓ Website reachable — HTTP {status}")
    print(f"✓ Final URL: {final_url}")
    print(f"✓ Page title: {title_text}" if title else "⚠ Page title not found")
    print(f"✓ Canonical URL: {canonical.group(1)}" if canonical else "⚠ Canonical URL not found")
    print("\nRead-only check. No website files were changed.")
    return 0


def check_links(site: Path) -> int:
    missing = []
    checked = 0
    for page in standalone_pages(site):
        text = page.read_text(encoding="utf-8", errors="ignore")
        for value in re.findall(r'(?:href|src)=["\']([^"\']+)["\']', text, re.I):
            if value.startswith(("#", "mailto:", "tel:", "javascript:", "data:", "http://", "https://", "//")):
                continue
            clean = unquote(value.split("#", 1)[0].split("?", 1)[0])
            if not clean:
                continue
            target = site / clean.lstrip("/") if clean.startswith("/") else page.parent / clean
            if clean == "/":
                target = site / "index.html"
            checked += 1
            if not target.exists():
                missing.append((page.name, value))
    print("\nJMSN · Website Link Check\n─────────────────────────")
    print(f"Site: {site}\n")
    if not missing:
        print(f"✓ Checked {checked} local links and assets")
        print("✓ No broken local links found")
    else:
        grouped = {}
        for page, value in missing:
            grouped.setdefault(value, []).append(page)
        print(f"⚠ {len(grouped)} missing local asset(s)/page(s), referenced {len(missing)} time(s)")
        for value, pages in grouped.items():
            print(f"  {value} — {', '.join(sorted(set(pages)))}")
    print("\nRead-only check. No website files were changed.")
    return 0


def preview_link_fix(site: Path, args: argparse.Namespace) -> int:
    safari_pages = []
    licensing_pages = []
    for page in standalone_pages(site):
        text = page.read_text(encoding="utf-8", errors="ignore")
        if "safari-pinned-tab.svg" in text:
            safari_pages.append(page.name)
        if "/licensing.html" in text:
            licensing_pages.append(page.name)
    print("\nJMSN · Website Link Repair Preview\n──────────────────────────────────")
    print(f"Site: {site}\n")
    print("Create from existing favicon.png:")
    print("  + favicon-16x16.png")
    print("  + favicon-32x32.png")
    print("  + apple-touch-icon.png")
    if licensing_pages:
        print(f"\nCorrect page link:\n  /licensing.html → /license.html ({', '.join(licensing_pages)})")
    if safari_pages:
        print("\nRemove unsupported Safari pinned-icon reference:")
        print(f"  {', '.join(safari_pages)}")
    if not args.apply:
        print("\nPreview only. No website files were changed.")
        return 0
    if not confirm("\nApply these link repairs?", args.yes):
        print("Cancelled. No website files were changed.")
        return 0
    source_icon = site / "favicon.png"
    if not source_icon.is_file():
        print("Stopped: favicon.png was not found.")
        return 1
    for filename, pixels in (("favicon-16x16.png", 16), ("favicon-32x32.png", 32), ("apple-touch-icon.png", 180)):
        result = subprocess.run(["sips", "-z", str(pixels), str(pixels), str(source_icon), "--out", str(site / filename)], capture_output=True)
        if result.returncode:
            print(f"Stopped while creating: {filename}")
            return result.returncode
        print(f"Created: {filename}")
    for page_name in licensing_pages:
        page = site / page_name
        page.write_text(page.read_text(encoding="utf-8").replace("/licensing.html", "/license.html"), encoding="utf-8")
        print(f"Updated: {page_name}")
    for page_name in safari_pages:
        page = site / page_name
        text = page.read_text(encoding="utf-8")
        updated = re.sub(r"\s*<link\b[^>]*safari-pinned-tab\.svg[^>]*>", "", text, flags=re.I)
        page.write_text(updated, encoding="utf-8")
        print(f"Updated: {page_name}")
    print("\nDone. Review with: jmsn website links")
    return 0


def audit_images(site: Path, args: argparse.Namespace) -> int:
    images = {}
    missing_alt = []
    for page in standalone_pages(site):
        text = page.read_text(encoding="utf-8", errors="ignore")
        for tag in re.findall(r"<img\b[^>]*>", text, re.I | re.S):
            source = re.search(r'src=["\']([^"\']+)["\']', tag, re.I)
            if not source:
                continue
            value = source.group(1)
            if not value.startswith(("/", "http://", "https://", "//")):
                path = page.parent / unquote(value.split("#", 1)[0].split("?", 1)[0])
            elif value.startswith("/"):
                path = site / unquote(value.split("#", 1)[0].split("?", 1)[0].lstrip("/"))
            else:
                continue
            if path.is_file():
                images[path] = path.stat().st_size
            if not re.search(r'\balt=["\']', tag, re.I):
                missing_alt.append(f"{page.name} → {value}")
    print("\nJMSN · Website Image Audit\n──────────────────────────")
    print(f"Site: {site}\n")
    print(f"Local images referenced: {len(images)}")
    if missing_alt:
        print(f"Images missing alt text: {len(missing_alt)}")
        for item in missing_alt[:args.count]:
            print(f"  {item}")
    else:
        print("✓ Every image tag has alt text")
    large = sorted(images.items(), key=lambda item: item[1], reverse=True)[:args.count]
    if large:
        print("\nLargest referenced images")
        for path, size in large:
            print(f"{size_text(size):>10}  {path.relative_to(site)}")
    print("\nRead-only check. No website files were changed.")
    return 0


def metadata_additions(page: Path, text: str) -> list[tuple[str, str]]:
    title, description = METADATA.get(page.name, (None, None))
    additions = []
    if title and not re.search(r"<title>.*?</title>", text, re.I | re.S):
        additions.append((f"title: {title}", f"  <title>{title}</title>"))
    if description and not re.search(r'<meta\s+name=["\']description["\']', text, re.I):
        additions.append((f"description: {description}", f'  <meta name="description" content="{description}">'))
    if title and not re.search(r'<meta\s+property=["\']og:title["\']', text, re.I):
        additions.append((f"Open Graph title: {title}", f'  <meta property="og:title" content="{title}">'))
    return additions


def fix_metadata(site: Path, args: argparse.Namespace) -> int:
    changes = []
    for page in standalone_pages(site):
        text = page.read_text(encoding="utf-8", errors="ignore")
        additions = metadata_additions(page, text)
        if additions:
            changes.append((page, text, additions))
    print("\nJMSN · Website Metadata Preview\n────────────────────────────────")
    print(f"Site: {site}\n")
    if not changes:
        print("Metadata is already complete.")
        return 0
    for page, _, additions in changes:
        print(page.name)
        for label, _ in additions:
            print(f"  + {label}")
    if not args.apply:
        print("\nPreview only. No website files were changed.")
        return 0
    if not confirm("\nApply these metadata improvements?", args.yes):
        print("Cancelled. No website files were changed.")
        return 0
    for page, text, additions in changes:
        insertion = "\n".join(html for _, html in additions)
        updated, count = re.subn(r"(<head(?:\s[^>]*)?>)", r"\1\n" + insertion, text, count=1, flags=re.I)
        if count != 1:
            print(f"Skipped: {page.name} (no <head> tag found)")
            continue
        page.write_text(updated, encoding="utf-8")
        print(f"Updated: {page.name}")
    print("\nDone. Review with: jmsn website")
    return 0
