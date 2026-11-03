"""Sync the homepage "Reading" item with the Goodreads currently-reading shelf.

Rewrites the HTML between the goodreads:start/end markers in index.html.
Run by .github/workflows/update-reading.yml; safe to run locally too.

Goodreads turned off its RSS feeds in October 2026, so this reads the
"Currently Reading" box on the public profile page instead.
"""
import html
import os
import re
import sys
import urllib.error
import urllib.request

USER_ID = os.environ.get("GOODREADS_USER_ID", "174056351")
PROFILE = f"https://www.goodreads.com/user/show/{USER_ID}"
SHELF = f"https://www.goodreads.com/review/list/{USER_ID}?shelf=currently-reading"
PAGE = os.path.join(os.path.dirname(__file__), "..", "index.html")
MAX_BOOKS = 2
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"


def warn(msg):
    # A Goodreads hiccup shouldn't fail the run or blank the page; surface it
    # as a GitHub Actions warning and keep whatever book is already shown.
    print(f"::warning::{msg}")
    sys.exit(0)


try:
    req = urllib.request.Request(PROFILE, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        profile = resp.read().decode("utf-8", errors="replace")
except (urllib.error.URLError, TimeoutError) as e:
    warn(f"Could not load Goodreads profile ({e}); leaving page unchanged.")

start = profile.find('id="currentlyReadingReviews"')
if start == -1:
    warn("No Currently Reading box on the Goodreads profile (layout changed or profile private); leaving page unchanged.")
end = profile.find('class="bigBoxBottom"', start)
section = profile[start:end if end != -1 else None]

books = [
    {
        # Drop subtitles ("Title: The Long Subtitle") to keep the card compact.
        "title": html.unescape(title).split(":")[0].strip(),
        "author": html.unescape(author).strip(),
        "url": "https://www.goodreads.com/book/show/" + book_id,
    }
    for book_id, title, author in re.findall(
        r'class="bookTitle" href="/book/show/(\d+)[^"]*">([^<]+)</a>.*?class="authorName"[^>]*>([^<]+)</a>',
        section,
        re.S,
    )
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
item = f'<p class="life-value">{" &amp; ".join(links)}</p>'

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
