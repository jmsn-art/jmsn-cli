# JMSN Guide

JMSN is one command that grows with you. You only install it once. The version numbers below describe the features that were added along the way; you do **not** need to install an older version to use a newer one.

## First time setup

Open Terminal and run:

```bash
cd ~/Downloads/jmsn-cli-v1
chmod +x install.sh
./install.sh
source ~/.zshrc
jmsn --version
```

If the last command shows a version number, JMSN is ready.

## Version 1.0 — Foundation

These are the original workspace commands.

```bash
jmsn status
jmsn clean --dry-run
jmsn clean
jmsn open desktop
jmsn open site
jmsn open art
jmsn open work
```

- `jmsn status` gives a small overview of Desktop and website Git status.
- `jmsn clean --dry-run` previews how Desktop files would be organized.
- `jmsn clean` shows the same plan and asks before moving anything.
- `jmsn open` opens the chosen workspace in Finder.

To create an Art Circle project:

```bash
jmsn art "Project Title"
```

To publish website changes already made in your site folder:

```bash
jmsn publish -m "Describe the update"
```

JMSN shows the changes and asks before it commits or pushes. If you are on a feature branch, it reminds you that a pull request must be merged before the live site changes.

## Version 1.1 — Downloads and Website Checks

Use these to understand Downloads and check the health of jmsn.art.

```bash
jmsn downloads
jmsn downloads clean --dry-run
jmsn duplicates
jmsn large
jmsn morning
jmsn doctor
```

- `jmsn downloads` categorizes files, shows the largest files, and finds exact duplicate groups. It does not move anything.
- `jmsn downloads clean --dry-run` previews safe category folders inside Downloads.
- `jmsn downloads clean` asks before moving the planned files.
- `jmsn duplicates` reviews exact duplicates by file contents.
- `jmsn duplicates trash "Art/duplicate.png"` moves a specifically confirmed duplicate to macOS Trash after asking. Trash is recoverable until emptied.
- `jmsn large` lists your largest files.
- `jmsn morning` is a calm daily overview.
- `jmsn doctor` is a compact overall check.

Website tools:

```bash
jmsn website
jmsn website fix --dry-run
jmsn website links
jmsn website images
jmsn website live
```

Start with the plain `jmsn website` check. Use every `--dry-run` command first. Commands with `--apply` always ask before changing website files.

## Version 1.2 — Art Project View

See what is inside an Art Circle project:

```bash
jmsn art --status
jmsn art show "Project Title"
```

`art --status` lists recent projects and their folder counts. `art show` lists actual files and sizes in Source, Working, Exports, and Web. Both are read-only.

To safely bring artwork into a project:

```bash
jmsn art import "/full/path/to/artwork.png" "Project Title" --dry-run
```

When the preview looks right, run the same command without `--dry-run`. JMSN copies the artwork to `Source`; it never moves or edits the original.

## Version 1.3 — Web Exports

Create web-ready copies from artwork in a project’s Source folder:

```bash
jmsn art export "Project Title" --dry-run
```

The preview shows a maximum-1600px web copy and a maximum-500px thumbnail for each supported image. To create them, run:

```bash
jmsn art export "Project Title"
```

JMSN writes the copies to the project’s `Web` folder. Source artwork is never overwritten or changed.

## Version 1.4 — Website Readiness

Before putting a work on the site, run:

```bash
jmsn art ready "Project Title"
```

It checks for:

- Source artwork
- Web export
- Thumbnail
- Website title
- Website description
- Alt text

It only reports what is present or missing. It does not edit your project or website.

## Version 1.5 — Artwork Details

Add the writing needed for a web-ready artwork:

```bash
jmsn art describe "Project Title"
```

JMSN asks for a website title, short description, and alt text. Press Return to keep an existing value. It shows the result and asks before saving it in the project’s `README.txt`.

Then run the readiness check again:

```bash
jmsn art ready "Project Title"
```

When it shows all checks complete, the project is ready for a final website review.

## Complete Art Circle workflow

Here is the usual sequence:

```bash
jmsn art "New Study"
jmsn art import "/full/path/to/artwork.png" "New Study" --dry-run
jmsn art import "/full/path/to/artwork.png" "New Study"
jmsn art export "New Study" --dry-run
jmsn art export "New Study"
jmsn art describe "New Study"
jmsn art ready "New Study"
jmsn art show "New Study"
```

At every step, look at the preview, then confirm only when it is right.

## Version 2 — Archive publishing assistant

When an Art Circle project passes `jmsn art ready`, Version 2 can prepare it for the full Archive:

```bash
jmsn art publish "Project Title" --dry-run
```

The preview shows the website image name, title, alt text, Archive count, and planned review branch. It does not change anything.

To create the review:

```bash
jmsn art publish "Project Title"
```

JMSN creates a separate website branch, copies the web-ready image, adds it to the **full Archive only**, and opens a draft GitHub pull request. It never updates the homepage, merges the pull request, or changes the source artwork.

It also checks the actual image contents first, so the same artwork cannot be added to the website twice under different names.

## Version 2.1 — Reference images

Gather openly-licensed reference images for an idea, like the single-gap broken circle motif:

```bash
jmsn art references "single-gap broken circle" --dry-run
```

The preview lists titles, creators, and licenses found via the [Openverse](https://openverse.org) API — a search engine for openly-licensed images. To download the previewed images:

```bash
jmsn art references "single-gap broken circle"
```

Images are saved to a general References folder by default. Add `--project-name "Project Title"` to save into an existing project's `References` folder instead. Use `--count` to change how many images to fetch (default 12, max 20).

Every download is logged in `SOURCES.txt` alongside the images, with each title, creator, and license, so the reference material stays properly attributed. Reference images are separate from a project's `Source` folder and are never treated as artwork.

## Version 2.2 — Pinterest batch

Generate Pinterest-ready pins from the pieces already published in the website's `images/` folder:

```bash
jmsn pinterest-batch --campaign "aug-2026-launch" --dry-run
jmsn pinterest-batch --campaign "aug-2026-launch" --limit 5
jmsn pinterest-batch --campaign "aug-2026-launch"
```

For each new image (tracked by filename + content hash in the staging folder's `processed.json`, so re-runs only touch new pieces):

- Center-crops and resizes to 1000×1500 and overlays the piece title (Fraunces) and "THE ART CIRCLE PROJECT" wordmark (JetBrains Mono). If the center-crop would trim more than 30% of the longer side, the pin is flagged `needs_review` — there's no automatic focal-point detection, so check these by eye.
- Writes an editable sidecar JSON (`title`, `description`, `needs_review`) to the staging folder's `metadata/` the first time it sees an image. Edit that file and re-run to pick up your changes — it's never overwritten once it exists.
- Samples SEO keywords from the staging folder's `keywords.yaml` and builds a UTM-tagged link (`utm_source=pinterest&utm_medium=pin&utm_campaign=<your --campaign>`), pointing at the matching jmsnart.store product page if one exists, or the jmsn.art archive otherwise.
- Adds the required AI-disclosure text from `keywords.yaml` to every row — this is never optional.

Everything lands in `<staging>/pinterest-batch-<date>/`: the cropped images and a `pins.csv` (rows needing review sorted first). The website repository is only ever read, never written to. Default staging folder is `~/Pictures/Art Circle/Pinterest`; override with `--staging`. Use `--force` to reprocess an image already marked done, and `--no-store-check` to skip the live jmsnart.store lookup and always use the jmsn.art fallback link.

## Safety rules

- `--dry-run` means preview only.
- JMSN asks before moving, copying, writing, committing, or pushing.
- Existing filenames are not overwritten.
- Duplicate cleanup sends selected files to Trash, not permanent deletion.
- Website checks are read-only unless you explicitly use an apply command and approve it.
