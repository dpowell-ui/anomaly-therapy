"""Set <lastmod> in sitemap.xml for the main (non-Notes) pages.

Usage, from the repo root (needs full git history):
    python3 tools/sitemap/update_lastmod.py

Each page's date is the date of the last commit that changed its real
content: title, meta description, structured data, or anything inside
<main>. Menu, footer, styling and whitespace edits don't move the date, so
Google can trust it. The Notes block belongs to tools/notes/build.py and is
left alone.

GitHub runs this after every push to main that touches a page
(.github/workflows/sitemap-dates.yml).
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SITE = "https://anomalytherapy.com"
NOTES = "<!-- notes:start"


def git(*args):
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True,
        encoding="utf-8",
    ).stdout


def content(page):
    """The parts of a page that count as content, whitespace-normalised."""
    page = re.sub(r"<!--.*?-->", "", page, flags=re.S)
    parts = re.findall(r"<title>.*?</title>", page, re.S)
    parts += re.findall(r'<meta\s+name="description"[^>]*>', page, re.S)
    parts += re.findall(
        r'<script type="application/ld\+json">.*?</script>', page, re.S
    )
    parts += re.findall(r"<main\b.*?</main>", page, re.S)
    return re.sub(r"\s+", " ", " ".join(parts))


def last_changed(filename):
    """Date (YYYY-MM-DD) of the newest commit that changed the content."""
    log = git("log", "--format=%H %as", "--", filename).split("\n")
    commits = [line.split() for line in log if line]
    if not commits:
        return None
    versions = [content(git("show", f"{sha}:{filename}")) for sha, _ in commits]
    for i, (_, date) in enumerate(commits):
        if i + 1 == len(commits) or versions[i] != versions[i + 1]:
            return date


def main():
    if git("rev-parse", "--is-shallow-repository").strip() == "true":
        sys.exit("Full git history is needed: run `git fetch --unshallow` first.")

    path = ROOT / "sitemap.xml"
    sitemap = path.read_text(encoding="utf-8")
    pages, marker, notes = sitemap.partition(NOTES)

    def update(match):
        entry, loc = match.group(0), match.group(1)
        filename = (loc.removeprefix(SITE).strip("/") or "index") + ".html"
        date = last_changed(filename) if (ROOT / filename).exists() else None
        if not date:
            print(f"skipped {loc}: no committed {filename}")
            return entry
        entry = re.sub(r"\s*<lastmod>.*?</lastmod>", "", entry)
        return entry.replace("</loc>", f"</loc>\n    <lastmod>{date}</lastmod>", 1)

    pages = re.sub(r"<url>\s*<loc>(.*?)</loc>.*?</url>", update, pages, flags=re.S)
    updated = pages + marker + notes
    if updated == sitemap:
        print("sitemap.xml already up to date")
    else:
        path.write_text(updated, encoding="utf-8")
        print("sitemap.xml updated")


if __name__ == "__main__":
    main()
