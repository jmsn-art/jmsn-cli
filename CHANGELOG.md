# Changelog

## 2.2.0 — 2026-08-23

- Added `jmsn pinterest-batch --campaign "..."` to generate Pinterest-ready pins from the website's `images/` folder: center-cropped 1000x1500 exports with a title + wordmark overlay, SEO title/description/keywords sampled from `keywords.yaml`, a required AI-disclosure field, and a UTM-tagged link (jmsnart.store product page if one exists, jmsn.art archive otherwise).
- Tracks already-processed images by filename + content hash in `processed.json`, and flags images for manual review when a center-crop would trim more than 30% of the longer side.
- Per-image title/description live in an editable sidecar JSON in the staging folder; auto-generated only when one doesn't already exist, so hand edits persist across runs.
- Reads from the website repo but never writes to it — all output (cropped images, `pins.csv`, sidecars, fonts, `keywords.yaml`) lives in a separate staging folder (default `~/Pictures/Art Circle/Pinterest`).

## 2.1.0 — 2026-08-08

- Added `jmsn art references "search terms"` to find and download openly-licensed reference images via the Openverse API.
- Reference downloads are previewable, confirmation-gated, and can target a general folder or an existing project's `References` folder with `--project-name`.
- Each downloaded image's title, creator, and license are logged in `SOURCES.txt` for attribution.

## 2.0.0 — 2026-08-03

- Added `jmsn art publish "Project Title"` for a previewed, Archive-only website handoff.
- Art publishing verifies project readiness, creates a separate review branch and draft pull request only after confirmation, and never updates the homepage or source artwork.
- Art publishing compares image contents first to prevent duplicate website artwork.

## 1.5.0 — 2026-08-03

- Added `jmsn art describe "Project Title"` for guided website title, description, and alt-text notes.
- Art descriptions preview the entered details and require confirmation before the project README is updated.

## 1.4.0 — 2026-08-03

- Added `jmsn art ready "Project Title"`, a read-only website-readiness checklist for Art Circle projects.
- New Art Circle project notes include slots for a website title, description, and alt text.

## 1.3.0 — 2026-08-03

- Added `jmsn art export "Project Title"` to make 1600px web copies and 500px thumbnails in a project's `Web` folder.
- Art exports are previewable, confirmation-gated, and never change or overwrite source artwork.

## 1.2.0 — 2026-08-03

- Added `jmsn art import` with dry-run preview and copy-only safety.
- Added `jmsn art show "Project Title"` for a read-only view of a project's files and sizes.
- Restricted Art Circle project references to the Art Circle folder for safer imports and inspection.

## Unreleased

## 1.1.0 — 2026-08-01

- Refactored JMSN into a modular Python package.
- Added Downloads analysis, cleanup previews, confirmed organization, duplicate review, recoverable Trash moves, and large-file review.
- Added Website health, metadata, local-link, image, and live-site checks.
- Added Art Circle project status and a daily `morning` dashboard.
- Added `doctor` for a compact overall health check.
- Added feature-branch safety warnings before publishing.

## 1.0.0

- Initial commands: Desktop cleanup, status, publishing, Art Circle project creation, and Finder workspace opening.
