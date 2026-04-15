"""Click CLI entry point."""

from __future__ import annotations

import csv
import io
import json

import click
from rich.console import Console
from rich.prompt import Prompt
from rich.table import Table

from jobster.config import Config
from jobster.db import get_companies, get_connection, init_db

console = Console()


@click.group()
def cli() -> None:
    """Jobster — Automated job application CLI tool."""
    init_db()


@cli.command()
@click.argument("query")
@click.option("--country", "-c", default=None, help="Country tag for discovered companies")
@click.option("--num-results", "-n", default=30, help="Number of search results")
@click.option("--reprocess", is_flag=True, help="Re-crawl URLs already in the database")
def discover(query: str, country: str | None, num_results: int, reprocess: bool) -> None:
    """Discover companies via Google search and extract contact info."""
    from jobster.discover import run_discovery

    run_discovery(query, country=country, num_results=num_results, reprocess=reprocess)


@cli.command()
@click.option("--country", "-c", default=None, help="Filter by country")
def browse(country: str | None) -> None:
    """Browse and manage discovered companies interactively."""
    from jobster.browse import run_browse

    run_browse(country=country)


@cli.command()
@click.option("--country", "-c", default=None, help="Filter by country")
@click.option("--limit", "-l", default=None, type=int, help="Max companies to process")
@click.option("--dry-run", is_flag=True, help="Generate PDFs but don't send")
def apply(country: str | None, limit: int | None, dry_run: bool) -> None:
    """Review and send applications to pending companies."""
    from jobster.apply import run_apply

    run_apply(country=country, limit=limit, dry_run=dry_run)


@cli.command()
@click.option("--country", "-c", default=None, help="Filter by country")
def status(country: str | None) -> None:
    """Show status of all tracked companies."""
    conn = get_connection()
    companies = get_companies(conn, country=country)
    conn.close()

    if not companies:
        console.print("[yellow]No companies found.[/yellow]")
        return

    table = Table(title="Companies")
    table.add_column("ID", style="dim", width=4)
    table.add_column("Name", style="bold")
    table.add_column("Country", width=10)
    table.add_column("Email")
    table.add_column("Form")
    table.add_column("Status", width=10)
    table.add_column("Applied", width=12)

    for c in companies:
        status_style = {
            "NEW": "cyan",
            "APPLIED": "green",
            "ERROR": "red",
            "SKIPPED": "dim",
        }.get(c.status, "white")
        table.add_row(
            str(c.id),
            c.name,
            c.country or "—",
            c.contact_email or "—",
            "Yes" if c.form_url else "—",
            f"[{status_style}]{c.status}[/{status_style}]",
            (c.applied_at or "—")[:10],
        )

    console.print(table)


@cli.command()
@click.option("--format", "fmt", type=click.Choice(["csv", "json"]), default="csv")
def export(fmt: str) -> None:
    """Export companies to CSV or JSON."""
    conn = get_connection()
    companies = get_companies(conn)
    conn.close()

    if not companies:
        console.print("[yellow]No companies to export.[/yellow]")
        return

    if fmt == "csv":
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "id", "name", "url", "country", "contact_email",
            "form_url", "description", "status", "created_at", "applied_at",
        ])
        for c in companies:
            writer.writerow([
                c.id, c.name, c.url, c.country, c.contact_email,
                c.form_url, c.description, c.status, c.created_at, c.applied_at,
            ])
        click.echo(output.getvalue())
    else:
        data = [
            {
                "id": c.id,
                "name": c.name,
                "url": c.url,
                "country": c.country,
                "contact_email": c.contact_email,
                "form_url": c.form_url,
                "description": c.description,
                "status": c.status,
                "created_at": c.created_at,
                "applied_at": c.applied_at,
            }
            for c in companies
        ]
        click.echo(json.dumps(data, indent=2))


@cli.command()
def config() -> None:
    """Configure Jobster settings interactively."""
    cfg = Config.load()
    console.print("[bold]Jobster Configuration[/bold]\n")
    console.print("Press Enter to keep current value.\n")

    cfg.name = Prompt.ask("Your name", default=cfg.name or "")
    cfg.email = Prompt.ask("Your email", default=cfg.email or "")
    cfg.gemini_api_key = Prompt.ask("Gemini API key", default=cfg.gemini_api_key or "")

    console.print("\n[dim]Optional — press Enter to skip:[/dim]")
    cv_input = Prompt.ask("Path to CV PDF [optional]", default=cfg.cv_path or "")
    cfg.cv_path = cv_input.strip() or None
    tpl_input = Prompt.ask(
        "Path to custom Typst template [optional, built-in default if blank]",
        default=cfg.template_path or "",
    )
    cfg.template_path = tpl_input.strip() or None

    cfg.save()
    console.print("\n[green]Config saved to ~/.jobster/config.toml[/green]")
