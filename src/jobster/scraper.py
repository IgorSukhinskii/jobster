"""Web scraping utilities: httpx + BeautifulSoup + link extraction."""

from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}

# Patterns that commonly indicate careers/contact pages
CONTACT_PATTERNS = re.compile(
    r"(career|jobs?|vacatur|werkenbij|contact|hiring|recruit|employ|join.us|"
    r"open.position|stellen|karriere|travaille|emploi|rekrytointi|työpaikat|lediga.tjänster)",
    re.IGNORECASE,
)

EMAIL_PATTERN = re.compile(
    r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"
)


async def fetch_page(url: str, *, timeout: float = 15.0) -> str | None:
    """Fetch a page and return its HTML, or None on failure."""
    try:
        async with httpx.AsyncClient(
            headers=HEADERS, follow_redirects=True, timeout=timeout
        ) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.text
    except (httpx.HTTPError, httpx.InvalidURL, Exception):
        return None


def extract_links(html: str, base_url: str) -> list[dict[str, str]]:
    """Extract all links from HTML as list of {text, href} dicts."""
    soup = BeautifulSoup(html, "html.parser")
    links = []
    seen = set()
    for a in soup.find_all("a", href=True):
        href = urljoin(base_url, a["href"])
        text = a.get_text(strip=True)[:100]
        if href not in seen:
            seen.add(href)
            links.append({"text": text, "href": href})
    return links


def find_contact_link_heuristic(
    links: list[dict[str, str]], base_domain: str
) -> str | None:
    """Try to find a contact/careers link using regex patterns.

    Returns the href if found, None otherwise.
    """
    candidates: list[tuple[int, str]] = []
    for link in links:
        href = link["href"]
        text = link["text"]
        parsed = urlparse(href)
        # Only consider links on the same domain
        if base_domain not in parsed.netloc:
            continue
        path_and_text = f"{parsed.path} {text}"
        if CONTACT_PATTERNS.search(path_and_text):
            # Prioritize careers/jobs over generic contact
            priority = 0 if re.search(r"career|jobs?|hiring|recruit", path_and_text, re.I) else 1
            candidates.append((priority, href))
    if candidates:
        candidates.sort()
        return candidates[0][1]
    return None


def extract_emails(html: str) -> list[str]:
    """Extract all email addresses from HTML text."""
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text()
    emails = EMAIL_PATTERN.findall(text)
    # Also check href="mailto:..." links
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.startswith("mailto:"):
            email = href.replace("mailto:", "").split("?")[0].strip()
            if email and email not in emails:
                emails.append(email)
    # Deduplicate while preserving order
    seen: set[str] = set()
    unique: list[str] = []
    for e in emails:
        lower = e.lower()
        if lower not in seen and not lower.endswith((".png", ".jpg", ".gif")):
            seen.add(lower)
            unique.append(e)
    return unique


def extract_description(html: str) -> str | None:
    """Extract a short description from meta tags or first paragraph."""
    soup = BeautifulSoup(html, "html.parser")
    # Try meta description
    meta = soup.find("meta", attrs={"name": "description"})
    if meta and meta.get("content"):
        return meta["content"][:300]
    # Try og:description
    og = soup.find("meta", attrs={"property": "og:description"})
    if og and og.get("content"):
        return og["content"][:300]
    # Fallback: first substantial paragraph
    for p in soup.find_all("p"):
        text = p.get_text(strip=True)
        if len(text) > 50:
            return text[:300]
    return None


def extract_title(html: str) -> str:
    """Extract page title, cleaned up."""
    soup = BeautifulSoup(html, "html.parser")
    if soup.title and soup.title.string:
        # Clean common suffixes
        title = soup.title.string.strip()
        for sep in [" | ", " - ", " — ", " – "]:
            if sep in title:
                title = title.split(sep)[0].strip()
        return title
    return "Unknown"
