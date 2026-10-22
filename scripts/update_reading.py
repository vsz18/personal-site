"""Sync the homepage "Reading" item with the Goodreads currently-reading shelf.

Rewrites the HTML between the goodreads:start/end markers in index.html.
Run by .github/workflows/update-reading.yml; safe to run locally too.
"""
import html
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET

USER_ID = os.environ.get("GOODREADS_USER_ID", "174056351")
FEED = f"https://www.goodreads.com/review/list_rss/{USER_ID}?shelf=currently-reading"
SHELF = f"https://www.goodreads.com/review/list/{USER_ID}?shelf=currently-reading"
PAGE = os.path.join(os.path.dirname(__file__), "..", "index.html")
MAX_BOOKS = 2

req = urllib.request.Request(FEED, headers={"User-Agent": "Mozilla/5.0 (personal-site reading sync)"})
with urllib.request.urlopen(req, timeout=30) as resp:
    root = ET.fromstring(resp.read())

books = [
    {
        # Drop subtitles ("Title: The Long Subtitle") to keep the strip compact.
        "title": item.findtext("title", "").split(":")[0].strip(),
        "author": item.findtext("author_name", "").strip(),
        "url": f"https://www.goodreads.com/book/show/{item.findtext('book_id', '').strip()}",
    }
    for item in root.iter("item")
]

if not books:
    # Between books: leave whatever is on the page rather than blanking it.
    print("Shelf is empty; leaving page unchanged.")
    sys.exit(0)

links = [
    f'<a href="{html.escape(b["url"])}" target="_blank" rel="noopener" title="{html.escape(b["title"])} by {html.escape(b["author"])} on Goodreads"><em>{html.escape(b["title"])}</em></a>'
    for b in books[:MAX_BOOKS]
]
if len(books) > MAX_BOOKS:
    links.append(f'<a href="{SHELF}" target="_blank" rel="noopener">+{len(books) - MAX_BOOKS} more</a>')
item = f'<span>&#128214; <span class="label">Reading:</span> {" &amp; ".join(links)}</span>'

page = open(PAGE, encoding="utf-8").read()
pattern = re.compile(r"(<!-- goodreads:start -->\n)(.*?)(\n\s*<!-- goodreads:end -->)", re.S)
match = pattern.search(page)
if not match:
    sys.exit("goodreads markers not found in index.html")
indent = re.match(r"\s*", match.group(2)).group(0)
updated = page[: match.start(2)] + indent + item + page[match.end(2):]

if updated != page:
    open(PAGE, "w", encoding="utf-8").write(updated)
    print("Updated:", ", ".join(b["title"] for b in books[:MAX_BOOKS]))
else:
    print("No change.")
