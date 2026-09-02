from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import random
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFont, ImageOps

from ..core import HOME, SITES, confirm

# --- Paths ---------------------------------------------------------------
# The repo is read-only for this command: nothing here ever writes under
# `repo_path`. All output lives in the staging folder.

DEFAULT_REPO = SITES / "jmsn.art"
DEFAULT_IMAGES_SUBDIR = "images"
DEFAULT_STAGING = HOME / "Pictures" / "Art Circle" / "Pinterest"

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}
# Skip derivative files a previous export step may have produced next to the
# originals (e.g. "-web", "-thumbnail" suffixes used by `jmsn art export`).
DERIVATIVE_SUFFIXES = ("-web", "-thumbnail", "-thumb")

STORE_PRODUCT_URL = "https://jmsnart.store/products/{slug}"
SITE_FALLBACK_URL = "https://jmsn.art/archive.html"

# Pillow's default decompression-bomb ceiling (~89M px) is too low for this
# catalog's print-resolution masters (e.g. 15000x9000 = 135M px). These are
# the artist's own trusted local files, so raise the ceiling instead of
# disabling the check entirely.
Image.MAX_IMAGE_PIXELS = 300_000_000

# --- Overlay layout config -------------------------------------------------
# Everything below is a tunable, not a magic number. Re-run with a small
# --limit after adjusting these to see the effect before batching the catalog.

CANVAS_SIZE = (1000, 1500)  # output pin size, 2:3
CROP_RISK_MAX_TRIM_RATIO = 0.30  # flag needs_review if center-crop removes more than this fraction of the longer side

SCRIM_HEIGHT_RATIO = 0.30  # bottom gradient, as a fraction of canvas height, for text legibility
SCRIM_MAX_OPACITY = 175  # 0-255, opacity at the very bottom of the gradient

TITLE_FONT_SIZE = 52
MIN_TITLE_FONT_SIZE = 30
MAX_TITLE_LINES = 2
TITLE_FONT_AXES = {"Weight": 600, "Optical Size": 72}  # Fraunces variable-font axes
TITLE_COLOR = (255, 255, 255, 255)
TITLE_MARGIN_SIDE = 56  # left/right margin used for wrapping and centering
TITLE_LINE_SPACING = 8
TITLE_WORDMARK_GAP = 18  # gap between the bottom of the title block and the top of the wordmark

WORDMARK_TEXT = "THE ART CIRCLE PROJECT"
WORDMARK_FONT_SIZE = 17
WORDMARK_FONT_AXES = {"Weight": 500}  # JetBrains Mono variable-font axis
WORDMARK_COLOR = (255, 255, 255, 210)
WORDMARK_LETTER_SPACING = 3
WORDMARK_MARGIN_BOTTOM = 40  # gap from the canvas bottom edge to the wordmark

TITLE_FONT_PATH = None  # set by resolve_fonts()
WORDMARK_FONT_PATH = None

# Keyword sampling: how many tags to pull from each keywords.yaml bucket.
CORE_MOTIF_RANGE = (2, 3)
STYLE_MEDIUM_RANGE = (1, 2)
BUYER_INTENT_RANGE = (1, 2)

# subject_composition tags only get included when the piece's title/filename
# hints at the imagery. No auto image analysis in v1 -- this is a filename
# text match only, so it is deliberately conservative (0 tags is the common case).
SUBJECT_HINTS = {
    "celestial art": ("celestial", "star", "sky", "cosmos"),
    "moon art print": ("moon", "lunar"),
    "earth from space art": ("earth", "globe", "planet"),
    "gas station art": ("gas", "pump", "station"),
    "divine light symbolism": ("light", "glow", "ray", "beam"),
}


# --- Small utilities ---------------------------------------------------

def sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "artwork"


def clean_title_from_filename(path: Path) -> str:
    stem = path.stem
    stem = re.sub(r"[_\-]+", " ", stem)
    stem = re.sub(r"\b\d{3,6}x\d{3,6}\b", "", stem, flags=re.IGNORECASE)  # drop resolution tokens
    drop_words = {"web", "thumbnail", "thumb", "final", "export", "print", "source", "concept", "proof", "v1", "v2"}
    words = [w for w in stem.split() if w.lower() not in drop_words]
    if not words:
        words = stem.split()  # fall back rather than produce an empty title
    cleaned = " ".join(w if w.isdigit() else w.capitalize() for w in words)
    return re.sub(r"\s+", " ", cleaned).strip() or path.stem


# --- Keyword bank ---------------------------------------------------------

REQUIRED_BUCKETS = ("core_motif", "style_medium", "subject_composition", "buyer_intent", "brand")


def load_keyword_bank(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit(f"keywords.yaml not found at: {path}")
    bank = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    for bucket in REQUIRED_BUCKETS:
        if not bank.get(bucket):
            raise SystemExit(f"keywords.yaml is missing or has an empty '{bucket}' list.")
    disclosure = bank.get("ai_disclosure") or {}
    if not disclosure.get("required") or not disclosure.get("text"):
        raise SystemExit("keywords.yaml must set ai_disclosure.required: true and a non-empty ai_disclosure.text.")
    return bank


def matching_subject_tags(subject_pool: list[str], context_text: str) -> list[str]:
    text = context_text.lower()
    return [tag for tag in subject_pool if any(hint in text for hint in SUBJECT_HINTS.get(tag, ()))]


def sample_pin_keywords(bank: dict, seed_key: str, context_text: str) -> dict:
    rng = random.Random(seed_key)  # stable per image, varied across the catalog
    core = rng.sample(bank["core_motif"], k=min(len(bank["core_motif"]), rng.randint(*CORE_MOTIF_RANGE)))
    style = rng.sample(bank["style_medium"], k=min(len(bank["style_medium"]), rng.randint(*STYLE_MEDIUM_RANGE)))
    subject_candidates = matching_subject_tags(bank["subject_composition"], context_text)
    subject = rng.sample(subject_candidates, k=1) if subject_candidates else []
    buyer = rng.sample(bank["buyer_intent"], k=min(len(bank["buyer_intent"]), rng.randint(*BUYER_INTENT_RANGE)))
    brand = rng.sample(bank["brand"], k=1)
    return {"core": core, "style": style, "subject": subject, "buyer": buyer, "brand": brand}


def flatten_keywords(groups: dict) -> list[str]:
    return groups["core"] + groups["style"] + groups["subject"] + groups["buyer"] + groups["brand"]


def build_placeholder_description(title: str, groups: dict) -> str:
    sentence = f"{title} — {' / '.join(groups['core'])}."
    if groups["style"]:
        sentence += f" {groups['style'][0].capitalize()}, part of {groups['brand'][0]}."
    else:
        sentence += f" Part of {groups['brand'][0]}."
    if groups["subject"]:
        sentence += f" {groups['subject'][0].capitalize()}."
    if groups["buyer"]:
        sentence += f" {groups['buyer'][0].capitalize()}."
    sentence += " (Placeholder description — edit this pin's sidecar JSON before upload.)"
    return sentence


# --- Cropping ---------------------------------------------------------

def center_crop_box(width: int, height: int, target_width: int, target_height: int, center_x: float = 0.5, center_y: float = 0.5) -> tuple[tuple[int, int, int, int], float]:
    """Crop to target_width:target_height, positioned at (center_x, center_y) as
    fractions of the source image (0.5, 0.5 is a true center-crop). The window
    size is unchanged by center_x/center_y -- only where it sits is."""
    target_ratio = target_width / target_height
    source_ratio = width / height
    if source_ratio > target_ratio:
        new_width = round(height * target_ratio)
        new_height = height
        trim_ratio = 1 - (new_width / width)
    else:
        new_width = width
        new_height = round(width / target_ratio)
        trim_ratio = 1 - (new_height / height)
    x0 = round(width * center_x - new_width / 2)
    y0 = round(height * center_y - new_height / 2)
    x0 = max(0, min(x0, width - new_width))
    y0 = max(0, min(y0, height - new_height))
    return (x0, y0, x0 + new_width, y0 + new_height), trim_ratio


def load_manual_crops(staging: Path) -> dict:
    """Optional per-image crop-position overrides for pieces where a plain
    center-crop cuts off something that matters. Keyed by the source filename
    (e.g. "Farm_00009.jpeg"), value {"center_x": 0.0-1.0, "center_y": 0.0-1.0}.
    Not auto-generated -- add entries after reviewing a piece's crop by eye."""
    path = staging / "manual_crops.json"
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def load_rgb(path: Path) -> Image.Image:
    image = Image.open(path)
    image = ImageOps.exif_transpose(image) or image
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        image = image.convert("RGBA")
        background = Image.new("RGB", image.size, (255, 255, 255))
        background.paste(image, mask=image.split()[-1])
        return background
    return image.convert("RGB")


# --- Fonts ---------------------------------------------------------

def load_variable_font(path: Path, size: int, axis_overrides: dict) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(str(path), size=size)
    try:
        axes = font.get_variation_axes()
    except Exception:
        return font
    values = []
    for axis in axes:
        name = axis["name"].decode() if isinstance(axis["name"], bytes) else axis["name"]
        values.append(axis_overrides.get(name, axis["default"]))
    try:
        font.set_variation_by_axes(values)
    except Exception:
        pass
    return font


def wrap_text(text: str, font: ImageFont.FreeTypeFont, max_width: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if not current or font.getlength(candidate) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def fit_title(title: str, canvas_width: int) -> tuple[ImageFont.FreeTypeFont, list[str]]:
    max_width = canvas_width - 2 * TITLE_MARGIN_SIDE
    size = TITLE_FONT_SIZE
    while size >= MIN_TITLE_FONT_SIZE:
        font = load_variable_font(TITLE_FONT_PATH, size, TITLE_FONT_AXES)
        lines = wrap_text(title, font, max_width)
        if len(lines) <= MAX_TITLE_LINES and all(font.getlength(line) <= max_width for line in lines):
            return font, lines
        size -= 2
    font = load_variable_font(TITLE_FONT_PATH, MIN_TITLE_FONT_SIZE, TITLE_FONT_AXES)
    lines = wrap_text(title, font, max_width)[:MAX_TITLE_LINES]
    if lines:
        last = lines[-1]
        while len(last) > 1 and font.getlength(last + "…") > max_width:
            last = last[:-1]
        lines[-1] = last + "…"
    return font, lines


# --- Drawing ---------------------------------------------------------

def add_bottom_scrim(canvas: Image.Image) -> Image.Image:
    width, height = canvas.size
    scrim_height = int(height * SCRIM_HEIGHT_RATIO)
    gradient = Image.new("L", (1, scrim_height))
    for y in range(scrim_height):
        gradient.putpixel((0, y), int(SCRIM_MAX_OPACITY * (y / max(1, scrim_height - 1))))
    alpha_mask = gradient.resize((width, scrim_height))
    scrim = Image.new("RGBA", (width, scrim_height), (0, 0, 0, 0))
    scrim.putalpha(alpha_mask)
    base = canvas.convert("RGBA")
    base.alpha_composite(scrim, dest=(0, height - scrim_height))
    return base.convert("RGB")


def draw_wordmark(draw: ImageDraw.ImageDraw, canvas_width: int, canvas_height: int, font: ImageFont.FreeTypeFont) -> float:
    widths = [font.getlength(char) for char in WORDMARK_TEXT]
    total_width = sum(widths) + WORDMARK_LETTER_SPACING * (len(WORDMARK_TEXT) - 1)
    ascent, descent = font.getmetrics()
    text_height = ascent + descent
    x = (canvas_width - total_width) / 2
    y = canvas_height - WORDMARK_MARGIN_BOTTOM - text_height
    for char, width in zip(WORDMARK_TEXT, widths):
        draw.text((x, y), char, font=font, fill=WORDMARK_COLOR)
        x += width + WORDMARK_LETTER_SPACING
    return text_height


def overlay_pin(canvas: Image.Image, title: str) -> Image.Image:
    canvas = add_bottom_scrim(canvas)
    draw = ImageDraw.Draw(canvas, "RGBA")
    wordmark_font = load_variable_font(WORDMARK_FONT_PATH, WORDMARK_FONT_SIZE, WORDMARK_FONT_AXES)
    wordmark_height = draw_wordmark(draw, canvas.size[0], canvas.size[1], wordmark_font)

    title_font, lines = fit_title(title, canvas.size[0])
    ascent, descent = title_font.getmetrics()
    line_height = ascent + descent
    block_height = line_height * len(lines) + TITLE_LINE_SPACING * (len(lines) - 1)
    wordmark_top = canvas.size[1] - WORDMARK_MARGIN_BOTTOM - wordmark_height
    title_bottom = wordmark_top - TITLE_WORDMARK_GAP
    y = title_bottom - block_height
    for line in lines:
        width = title_font.getlength(line)
        x = (canvas.size[0] - width) / 2
        draw.text((x, y), line, font=title_font, fill=TITLE_COLOR)
        y += line_height + TITLE_LINE_SPACING
    return canvas


# --- Link building ---------------------------------------------------------

def store_product_exists(url: str, timeout: float = 5.0) -> bool:
    try:
        request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "jmsn-cli-pinterest-batch/1"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status == 200
    except (urllib.error.URLError, TimeoutError, ValueError):
        return False


def build_link(slug: str, campaign: str, check_store: bool) -> str:
    utm = urllib.parse.urlencode({"utm_source": "pinterest", "utm_medium": "pin", "utm_campaign": campaign})
    store_url = STORE_PRODUCT_URL.format(slug=slug)
    if check_store and store_product_exists(store_url):
        return f"{store_url}?{utm}"
    return f"{SITE_FALLBACK_URL}?{utm}"


# --- Main pipeline ---------------------------------------------------------

def resolve_fonts(staging: Path) -> None:
    global TITLE_FONT_PATH, WORDMARK_FONT_PATH
    TITLE_FONT_PATH = staging / "fonts" / "Fraunces-Variable.ttf"
    WORDMARK_FONT_PATH = staging / "fonts" / "JetBrainsMono-Variable.ttf"
    missing = [p for p in (TITLE_FONT_PATH, WORDMARK_FONT_PATH) if not p.is_file()]
    if missing:
        names = ", ".join(p.name for p in missing)
        raise SystemExit(f"Missing font file(s) in {staging / 'fonts'}: {names}")


def iter_source_images(images_dir: Path) -> list[Path]:
    images = []
    for path in sorted(images_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        if path.stem.lower().endswith(DERIVATIVE_SUFFIXES):
            continue
        images.append(path)
    return images


def load_processed(log_path: Path) -> dict:
    if not log_path.is_file():
        return {}
    return json.loads(log_path.read_text(encoding="utf-8"))


def load_sidecar(sidecar_path: Path, filename: Path, bank: dict) -> tuple[dict, bool]:
    """Return (sidecar, created_new)."""
    if sidecar_path.is_file():
        return json.loads(sidecar_path.read_text(encoding="utf-8")), False
    title = clean_title_from_filename(filename)
    groups = sample_pin_keywords(bank, filename.name, title)
    sidecar = {
        "title": title,
        "description": build_placeholder_description(title, groups),
        "needs_review": True,
    }
    return sidecar, True


def run(args: argparse.Namespace) -> int:
    repo = args.repo_path or DEFAULT_REPO
    staging = args.staging or DEFAULT_STAGING
    images_dir = repo / args.images_subdir

    print("\nJMSN · Pinterest Batch\n───────────────────────")
    if not (repo / ".git").is_dir():
        print(f"Not a git repository: {repo}")
        return 1
    if not images_dir.is_dir():
        print(f"Image folder not found: {images_dir}")
        return 1

    resolve_fonts(staging)
    bank = load_keyword_bank(staging / "keywords.yaml")
    manual_crops = load_manual_crops(staging)
    metadata_dir = staging / "metadata"
    metadata_dir.mkdir(parents=True, exist_ok=True)
    processed_log = staging / "processed.json"
    processed = load_processed(processed_log)

    sources = iter_source_images(images_dir)
    print(f"Repo images folder: {images_dir}  ({len(sources)} file(s) found)")

    if args.only:
        wanted = set(args.only)
        sources = [path for path in sources if path.name in wanted]
        missing = wanted - {path.name for path in sources}
        if missing:
            print(f"--only name(s) not found in {images_dir}: {', '.join(sorted(missing))}")
            return 1

    candidates = []
    for path in sources:
        digest = sha256_file(path)
        if not args.force and processed.get(path.name, {}).get("hash") == digest:
            continue
        candidates.append((path, digest))
    if args.limit is not None:
        candidates = candidates[: args.limit]

    if not candidates:
        print("Nothing new to process.")
        return 0

    print(f"New (or --force'd) image(s) to process: {len(candidates)}")
    for path, _ in candidates:
        print(f"  {path.relative_to(repo)}")

    if args.dry_run:
        print("\nPreview only. No images, sidecars, pins.csv, or processed.json were written.")
        return 0
    if not confirm(f"\nProcess these {len(candidates)} image(s) and write a Pinterest batch?", args.yes):
        print("Cancelled. Nothing was written.")
        return 0

    date_stamp = dt.datetime.now().strftime("%Y-%m-%d")
    batch_dir = staging / f"pinterest-batch-{date_stamp}"
    batch_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    ai_disclosure_text = bank["ai_disclosure"]["text"]
    failures = 0
    for path, digest in candidates:
        # Keyed by the full original filename, not just the stem: several
        # pieces in this catalog exist as both a .jpeg and a .png with the
        # same stem (e.g. Farm_00001.jpeg / Farm_00001.png), which would
        # otherwise collide on one sidecar and overwrite one pin's output.
        file_key = path.name.replace(".", "_")
        sidecar_path = metadata_dir / f"{file_key}.json"
        sidecar, created_new = load_sidecar(sidecar_path, path, bank)
        if created_new:
            sidecar_path.write_text(json.dumps(sidecar, indent=2) + "\n", encoding="utf-8")

        try:
            image = load_rgb(path)
        except Exception as error:
            print(f"Could not open {path.name}: {error}")
            failures += 1
            continue

        override = manual_crops.get(path.name)
        center_x = override.get("center_x", 0.5) if override else 0.5
        center_y = override.get("center_y", 0.5) if override else 0.5
        box, trim_ratio = center_crop_box(image.width, image.height, *CANVAS_SIZE, center_x=center_x, center_y=center_y)
        crop_risk = trim_ratio > CROP_RISK_MAX_TRIM_RATIO
        cropped = image.crop(box).resize(CANVAS_SIZE, Image.LANCZOS)
        final = overlay_pin(cropped, sidecar["title"])

        output_name = f"{file_key}.jpg"
        final.save(batch_dir / output_name, format="JPEG", quality=92)

        groups = sample_pin_keywords(bank, path.name, sidecar["title"])
        keywords = flatten_keywords(groups)
        slug = slugify(sidecar["title"])
        link = build_link(slug, args.campaign, check_store=not args.no_store_check)
        # A manual crop override means a human already looked at and positioned
        # this crop -- don't let the automatic crop-risk heuristic re-flag it
        # forever after. The sidecar's own needs_review (e.g. title still an
        # unreviewed filename guess) still applies regardless.
        needs_review = bool(sidecar.get("needs_review")) or (crop_risk and not override)

        rows.append({
            "filename": output_name,
            "title": sidecar["title"],
            "description": sidecar["description"],
            "keywords": ", ".join(keywords),
            "link": link,
            "ai_disclosure": ai_disclosure_text,
            "needs_review": needs_review,
        })

        reasons = []
        if override:
            reasons.append(f"manual crop ({center_x:.2f}, {center_y:.2f})")
        if crop_risk:
            reasons.append(f"center-crop trims {trim_ratio:.0%}")
        if sidecar.get("needs_review") and created_new:
            reasons.append("new sidecar, unreviewed")
        flag = f"  [needs review: {', '.join(reasons)}]" if needs_review else ""
        print(f"Processed: {path.name} → {output_name}{flag}")

        processed[path.name] = {"hash": digest, "processed_at": dt.datetime.now().isoformat(timespec="seconds"), "output": output_name}

    processed_log.write_text(json.dumps(processed, indent=2) + "\n", encoding="utf-8")

    # Merge into any existing pins.csv for this batch date rather than
    # overwriting it -- otherwise reprocessing a handful of files (e.g. with
    # --only after a manual recrop) would wipe out every other row already
    # written earlier that day.
    csv_path = batch_dir / "pins.csv"
    existing_rows = {}
    if csv_path.is_file():
        with csv_path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                row["needs_review"] = row["needs_review"] == "True"
                existing_rows[row["filename"]] = row
    for row in rows:
        existing_rows[row["filename"]] = row
    merged_rows = sorted(existing_rows.values(), key=lambda row: not row["needs_review"])  # needs_review=True first

    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["filename", "title", "description", "keywords", "link", "ai_disclosure", "needs_review"])
        writer.writeheader()
        writer.writerows(merged_rows)
    rows = merged_rows

    review_count = sum(1 for row in rows if row["needs_review"])
    print(f"\nWrote {len(rows)} pin(s) to: {batch_dir}")
    print(f"  {review_count} flagged needs_review=true (sorted first in pins.csv)")
    if failures:
        print(f"  {failures} image(s) could not be opened and were skipped.")
    print("Source artwork in the repository was not changed.")
    return 1 if failures else 0
