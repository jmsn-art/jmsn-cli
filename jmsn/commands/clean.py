from __future__ import annotations

import argparse
import shutil

from ..core import DESKTOP, confirm, unique_destination


def build_cleanup_plan():
    folders = {name: DESKTOP / name for name in ("Art", "Work", "Financial", "Screenshots", "PDFs", "Code", "Archives", "Documents", "Images")}
    protected = set(folders) | {".DS_Store", ".localized"}
    art_terms = ("duchamp", "art circle", "farm_", "skyscraper", "rooms", "iconic_tower")
    work_terms = ("rural", "site_model", "nvh", "justice search", "property", "assessment", "assessor", "parcel", "valuation")
    financial_terms = ("irs", "ein", "credit union", "account details", "tax", "invoice", "receipt", "bank")
    plan = []
    if not DESKTOP.is_dir():
        return plan
    for item in DESKTOP.iterdir():
        if item.name in protected or item.name.startswith(".") or item.is_dir():
            continue
        name, ext = item.name.lower(), item.suffix.lower()
        if name.startswith(("screenshot ", "lwscreenshot")): target = folders["Screenshots"]
        elif any(term in name for term in financial_terms): target = folders["Financial"]
        elif any(term in name for term in work_terms): target = folders["Work"]
        elif any(term in name for term in art_terms): target = folders["Art"]
        elif ext in {".html", ".css", ".js", ".py", ".sh", ".json"}: target = folders["Code"]
        elif ext in {".zip", ".tar", ".gz", ".dmg", ".pkg"}: target = folders["Archives"]
        elif ext == ".pdf": target = folders["PDFs"]
        elif ext in {".numbers", ".pages", ".doc", ".docx", ".txt", ".rtf"}: target = folders["Documents"]
        elif ext in {".png", ".jpg", ".jpeg", ".webp", ".heic", ".gif"}: target = folders["Images"]
        else: continue
        plan.append((item, target))
    return plan


def run(args: argparse.Namespace) -> int:
    print("\nJMSN · Desktop cleanup\n──────────────────────")
    plan = build_cleanup_plan()
    if not plan:
        print("Nothing to organize.")
        return 0
    for source, folder in plan:
        print(f"{source.name}  →  {folder.name}/")
    if args.dry_run:
        print("\nPreview only. No files moved.")
        return 0
    if not confirm("\nMove these files?", args.yes):
        print("Cancelled.")
        return 0
    for source, folder in plan:
        shutil.move(str(source), str(unique_destination(folder, source.name)))
        print(f"Moved: {source.name}")
    print("\nDone.")
    return 0
