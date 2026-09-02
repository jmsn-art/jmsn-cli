# JMSN Version 2

Your personal Mac command-line assistant.

Licensed under the [MIT License](LICENSE).

For a plain-language walkthrough of every version, see the [JMSN Guide](GUIDE.md).

## Commands

```bash
jmsn status
jmsn downloads
jmsn downloads --path ~/Downloads
jmsn downloads clean --dry-run
jmsn downloads clean
jmsn duplicates
jmsn large
jmsn morning
jmsn doctor
jmsn website
jmsn website fix --dry-run
jmsn website fix --apply
jmsn website links
jmsn website links fix --dry-run
jmsn website links fix --apply
jmsn website images
jmsn website live
jmsn duplicates trash "Art/duplicate.png"
jmsn clean --dry-run
jmsn clean
jmsn publish
jmsn publish -m "Update homepage"
jmsn art "New Circle Study"
jmsn art --status
jmsn art import "/path/to/artwork.png" "Project Title" --dry-run
jmsn art show "Project Title"
jmsn art export "Project Title" --dry-run
jmsn art ready "Project Title"
jmsn art describe "Project Title"
jmsn art publish "Project Title" --dry-run
jmsn art references "single-gap broken circle" --dry-run
jmsn art references "single-gap broken circle" --project-name "Project Title"
jmsn open site
jmsn open art
jmsn open work
```

## Install

1. Unzip the download.
2. Open Terminal.
3. Run:

```bash
cd ~/Downloads/jmsn-cli-v1
chmod +x install.sh
./install.sh
source ~/.zshrc
```

Then test:

```bash
jmsn status
```

## Safety

- Never deletes files.
- Cleanup asks for confirmation.
- `--dry-run` previews moves.
- Existing filenames are not overwritten.
- Publishing displays Git changes and asks before committing and pushing.
- Publishing warns when you are on a feature branch, since a feature-branch push needs a pull request before it can update the live site.
- `jmsn downloads` only reads file names, sizes, and contents needed to identify exact duplicates. It never moves, renames, uploads, or deletes files.
- `jmsn downloads clean --dry-run` previews a proposed Downloads organization. It never moves files.
- `jmsn downloads clean` shows the plan, then asks before moving files into category folders inside Downloads. It never deletes files or overwrites an existing filename.
- `jmsn duplicates` recursively reviews exact SHA-256 duplicate files in Downloads. It only reports; it never deletes files.
- `jmsn duplicates trash "relative/path"` accepts only currently confirmed duplicates, then moves the named copies to macOS Trash after confirmation. Trash remains recoverable until emptied.
- `jmsn large` lists the largest files inside Downloads and its category folders. It only reports.
- `jmsn art --status` lists recent Art Circle projects and file counts for each working folder. It only reports.
- `jmsn art import` copies an artwork into an existing project's `Source` folder. `--dry-run` previews the import, and the original artwork is never moved.
- `jmsn art show "Project Title"` lists the files and sizes inside an Art Circle project. It only reports.
- `jmsn art export "Project Title" --dry-run` previews a 1600px web copy and 500px thumbnail for each supported image in `Source`. Running it without `--dry-run` asks before creating copies in `Web`; source artwork is never changed or overwritten.
- `jmsn art ready "Project Title"` checks for source artwork, a web export, thumbnail, website title, description, and alt text. It only reports and never changes the website.
- `jmsn art describe "Project Title"` guides you through adding a website title, description, and alt text to the project's README. It previews the details and asks before saving.
- `jmsn art publish "Project Title" --dry-run` previews adding one completed project to the full Archive. Without `--dry-run`, it asks before creating a website review branch and draft pull request. It never changes source artwork or the homepage.
- Art publishing compares file contents first, so it will not add an artwork that is already in the website image collection.
- `jmsn art references "search terms" --dry-run` previews openly-licensed reference images found via the Openverse API. Running it without `--dry-run` asks before downloading them into a general References folder, or into an existing project's `References` folder with `--project-name "Project Title"`.
- Reference downloads never touch source artwork or other project files, and each image's title, creator, and license are logged in `SOURCES.txt` for attribution.
- `jmsn morning` gives a short, read-only daily check-in across Desktop, Downloads, and your website repository.
- `jmsn doctor` provides a compact overall check of Desktop, Downloads, website/Git, links, and image size.
- `jmsn website` checks essential local website files, page metadata, and Git status. It only reports.
- `jmsn website fix --dry-run` previews missing titles, descriptions, and Open Graph titles. It does not edit the site.
- `jmsn website fix --apply` shows the same preview and asks before inserting only the missing metadata.
- `jmsn website links` checks every local page, image, and asset reference without changing the site.
- `jmsn website links fix --dry-run` previews standard favicon assets and broken-link repairs without editing the site.
- `jmsn website links fix --apply` asks before creating favicon sizes, correcting the license link, and removing unsupported Safari pinned-icon references.
- `jmsn website images` reports the largest referenced images and image tags missing alt text. It only reports.
- `jmsn website live` checks whether the public site responds and reports its title and canonical URL. It only reports.
