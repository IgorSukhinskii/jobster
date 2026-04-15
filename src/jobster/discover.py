"""Discovery pipeline: Google search → site crawl → extraction → SQLite."""

from __future__ import annotations

import asyncio
import re
from urllib.parse import urlparse

import click
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from jobster.config import Config
from jobster.db import get_connection, get_known_urls, init_db, upsert_company
from jobster.llm import extract_contact_info, find_contact_link
from jobster.scraper import (
    extract_description,
    extract_emails,
    extract_links,
    extract_title,
    fetch_page,
    find_contact_link_heuristic,
)

console = Console()


def google_search(query: str, num_results: int = 30) -> list[str]:
    """Search Google and return a list of URLs.

    Uses the googlesearch-python library (no API key needed).
    """
    try:
        from googlesearch import search

        results = list(search(query, num_results=num_results, sleep_interval=2))
        return results
    except ImportError:
        console.print(
            "[red]googlesearch-python not installed. "
            "Install it with: pip install googlesearch-python[/red]"
        )
        return []


async def process_company(
    url: str,
    country: str | None,
    api_key: str,
) -> dict | None:
    """Process a single company URL: fetch, find contact page, extract info."""
    # Fetch homepage
    html = await fetch_page(url)
    if not html:
        return None

    parsed = urlparse(url)
    base_domain = parsed.netloc.replace("www.", "")
    name = extract_title(html)
    description = extract_description(html)

    # Find contact/careers page
    links = extract_links(html, url)
    contact_url = find_contact_link_heuristic(links, base_domain)

    if not contact_url and api_key:
        # Fallback to LLM
        contact_url = find_contact_link(api_key, links)

    # Extract contact info from the contact page (or homepage if no contact page found)
    contact_email = None
    form_url = None

    if contact_url and contact_url != url:
        contact_html = await fetch_page(contact_url)
        if contact_html:
            emails = extract_emails(contact_html)
            if emails and api_key:
                llm_info = extract_contact_info(api_key, contact_html)
                contact_email = llm_info.get("email")
                form_url = llm_info.get("form_url")
            elif emails:
                # Pick the most likely HR email heuristically
                contact_email = _pick_best_email(emails)

    # Also check homepage emails as fallback
    if not contact_email:
        homepage_emails = extract_emails(html)
        if homepage_emails:
            if api_key:
                llm_info = extract_contact_info(api_key, html)
                contact_email = llm_info.get("email")
                if not form_url:
                    form_url = llm_info.get("form_url")
            else:
                contact_email = _pick_best_email(homepage_emails)

    return {
        "name": name,
        "url": url,
        "country": country,
        "contact_email": contact_email,
        "form_url": form_url,
        "description": description,
    }


def _pick_best_email(emails: list[str]) -> str | None:
    """Pick the most likely HR/application email from a list."""
    hr_patterns = re.compile(r"(hr|career|jobs?|recruit|hiring|info|office|hello|contact)", re.I)
    for email in emails:
        if hr_patterns.search(email.split("@")[0]):
            return email
    return emails[0] if emails else None


async def _process_batch(
    urls: list[str],
    country: str | None,
    api_key: str,
) -> list[dict]:
    """Process a batch of URLs concurrently (limited concurrency)."""
    sem = asyncio.Semaphore(5)  # Max 5 concurrent requests

    async def limited(url: str) -> dict | None:
        async with sem:
            return await process_company(url, country, api_key)

    tasks = [limited(url) for url in urls]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    return [r for r in results if isinstance(r, dict)]


def run_discovery(
    query: str,
    country: str | None = None,
    num_results: int = 30,
    reprocess: bool = False,
) -> None:
    """Main discovery pipeline."""
    config = Config.load()
    api_key = config.gemini_api_key
    init_db()

    console.print(f"[bold]Searching:[/bold] {query}")

    # Step 1: Google search
    with Progress(
        SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console
    ) as progress:
        progress.add_task("Searching Google...", total=None)
        urls = google_search(query, num_results=num_results)

    if not urls:
        console.print("[red]No results found.[/red]")
        return

    # Step 1b: Skip URLs already in the database
    if not reprocess:
        conn = get_connection()
        known = get_known_urls(conn)
        conn.close()
        new_urls = [u for u in urls if u not in known]
        skipped = len(urls) - len(new_urls)
        if skipped:
            console.print(
                f"[dim]Skipping {skipped} URL(s) already in database. "
                f"Use --reprocess to re-crawl them.[/dim]"
            )
        urls = new_urls

    if not urls:
        console.print("[yellow]All found URLs are already in the database.[/yellow]")
        return

    console.print(f"Found [bold]{len(urls)}[/bold] new URLs, processing...")

    # Step 2: Process each URL
    with Progress(
        SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console
    ) as progress:
        task = progress.add_task(f"Processing {len(urls)} sites...", total=None)
        companies = asyncio.run(_process_batch(urls, country, api_key))

    # Step 3: Store in SQLite
    conn = get_connection()
    stored = 0
    with_email = 0
    with_form = 0
    no_contact = 0

    for company in companies:
        upsert_company(conn, **company)
        stored += 1
        if company["contact_email"]:
            with_email += 1
        if company["form_url"]:
            with_form += 1
        if not company["contact_email"] and not company["form_url"]:
            no_contact += 1

    conn.close()

    console.print(
        f"\n[bold green]Done![/bold green] "
        f"Found {stored} companies, "
        f"{with_email} with email, "
        f"{with_form} with forms, "
        f"{no_contact} no contact found"
    )
