import requests
from bs4 import BeautifulSoup

# ── Config ────────────────────────────────────────────────────────────────────
URL = "https://www.passerellesnumeriques.org/what-we-do/cambodia/"

# FIX 1: Add a User-Agent header so the server doesn't block or filter the request
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    )
}

# ── Fetch ─────────────────────────────────────────────────────────────────────
response = requests.get(URL, headers=HEADERS, timeout=15)
response.raise_for_status()
soup = BeautifulSoup(response.text, "html.parser")

# FIX 2: Remove noise tags BEFORE extracting anything.
# nav/footer appear twice in the HTML (mobile + desktop menus),
# which inflates heading/paragraph/link counts with junk.
for tag in soup(["nav", "footer", "script", "style", "noscript"]):
    tag.decompose()


# ── Helpers ───────────────────────────────────────────────────────────────────
def normalize_text(text: str) -> str:
    return " ".join(text.lower().split())


# Map each heading tag to its numeric priority (lower = more important)
HEADING_LEVEL = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}


def extract_section_text(soup, heading_text: str) -> list:
    """
    Find the heading whose text contains `heading_text`, then collect
    all content until the next heading of EQUAL OR HIGHER rank.

    FIX 3 (main bug): The original code always broke on h1/h2/h3.
    That meant a section under an <h2> would stop the moment it hit
    the first <h3> sub-heading — returning empty results for sections
    like "Contact Us" which has <h3> children (Address, Phone, Email).

    Now we only stop at headings of the SAME LEVEL OR HIGHER.
    e.g.  found <h2>  →  stop only at <h1> or <h2>
          found <h3>  →  stop only at <h1>, <h2>, or <h3>

    FIX 4 (fallback): WordPress often wraps sections in <div>/<section>
    containers, so headings and content aren't always direct siblings.
    If Strategy 1 (same-level siblings) finds nothing, Strategy 2 walks
    up one level and searches within the parent container.
    """
    target = normalize_text(heading_text)

    for heading in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
        if target not in normalize_text(heading.get_text(" ", strip=True)):
            continue

        found_level = HEADING_LEVEL.get(heading.name, 99)
        # Only break at a heading that is equally or more important
        stop_tags = [k for k, v in HEADING_LEVEL.items() if v <= found_level]

        content = []

        # ── Strategy 1: direct siblings at the same DOM level ────────────
        for sibling in heading.find_next_siblings():
            if sibling.name in stop_tags:
                break
            text = sibling.get_text(" ", strip=True)
            if text:
                content.append(text)

        # ── Strategy 2: walk the parent container (handles nested divs) ──
        if not content:
            parent = heading.parent
            if parent:
                collecting = False
                for child in parent.children:
                    if not hasattr(child, "name"):  # skip NavigableString
                        continue
                    if child == heading:
                        collecting = True
                        continue
                    if collecting:
                        if child.name in stop_tags:
                            break
                        text = child.get_text(" ", strip=True)
                        if text:
                            content.append(text)

        return content  # return on the first matching heading

    return []


# ── Basic metadata ────────────────────────────────────────────────────────────
title_tag = soup.find("h1")
if title_tag is None:
    raise ValueError("Could not find an <h1> on the page")

title_text = title_tag.get_text(strip=True)

headings = [
    tag.get_text(strip=True)
    for tag in soup.find_all(["h1", "h2", "h3"])
    if tag.get_text(strip=True)
]

paragraphs = [
    tag.get_text(strip=True)
    for tag in soup.find_all("p")
    if tag.get_text(strip=True)
]

# FIX 5: Deduplicate links and keep only real absolute URLs.
# The original code collected every href including "#", "javascript:void(0)",
# and relative paths — and counted nav links twice due to the duplicate menus.
seen_links = set()
links = []
for tag in soup.find_all("a", href=True):
    href = tag["href"].strip()
    if href.startswith("http") and href not in seen_links:
        seen_links.add(href)
        links.append(href)

# ── Save raw HTML ─────────────────────────────────────────────────────────────
with open("full_page.html", "w", encoding="utf-8") as f:
    f.write(response.text)

# ── Summary ───────────────────────────────────────────────────────────────────
print("status             :", response.status_code)
print("content-type       :", response.headers.get("Content-Type"))
print("title              :", title_text)
print("total html chars   :", len(response.text))
print("total headings     :", len(headings))
print("total paragraphs   :", len(paragraphs))
print("total links (dedup):", len(links))
print("saved html to      : full_page.html")

print("\n--- Headings ---")
for h in headings:
    print(" -", h)

# ── Section extractions ───────────────────────────────────────────────────────
sections = [
    "Contact Us",
    "Our Training Program",
    "Our Values",
    "Mission Statement", 
    "Our Selection Process",
    "Partnerwith us!",
    " Our PNC Testimonies", # does not exist on this page → will print "Not found"
]

for query in sections:
    result = extract_section_text(soup, query)
    print(f"\n--- {query} ---")
    if result:
        for item in result:
            print(" -", item)
    else:
        print("  Not found")

# ── Links ─────────────────────────────────────────────────────────────────────
print("\n--- First 20 unique absolute links ---")
for link in links[:20]:
    print(" -", link)