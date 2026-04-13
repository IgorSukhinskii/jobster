"""Application pipeline: template filling → batch review → sending."""

from __future__ import annotations

import email.message
import smtplib
from datetime import date
from pathlib import Path

from rich.console import Console
from rich.prompt import Prompt
from rich.table import Table

from jobster.config import Config
from jobster.db import (
    Company,
    get_companies,
    get_connection,
    init_db,
    record_application,
    update_company_status,
)
from jobster.llm import generate_company_text
from jobster.template import render_cover_letter

console = Console()


def _prepare_applications(
    companies: list[Company], config: Config
) -> list[dict]:
    """Generate cover letter text and prepare application data."""
    applications = []
    for company in companies:
        company_text = generate_company_text(
            config.gemini_api_key,
            company.name,
            company.description or "",
        )
        applications.append({
            "company": company,
            "company_text": company_text,
            "approved": False,
        })
    return applications


def _batch_review(applications: list[dict]) -> list[dict]:
    """Interactive batch review of pending applications."""
    table = Table(title="Pending Applications")
    table.add_column("#", style="dim", width=4)
    table.add_column("Company", style="bold")
    table.add_column("Method", width=8)
    table.add_column("Contact")
    table.add_column("Company-specific text", max_width=50)

    for i, app in enumerate(applications):
        company = app["company"]
        method = "email" if company.contact_email else "form" if company.form_url else "none"
        contact = company.contact_email or company.form_url or "—"
        table.add_row(str(i + 1), company.name, method, contact, app["company_text"])

    console.print(table)
    console.print()

    for i, app in enumerate(applications):
        company = app["company"]
        choice = Prompt.ask(
            f"[{i+1}/{len(applications)}] {company.name}",
            choices=["y", "n", "e"],
            default="y",
        )
        if choice == "y":
            app["approved"] = True
        elif choice == "e":
            new_text = Prompt.ask("Enter new company-specific text")
            app["company_text"] = new_text
            app["approved"] = True
        # 'n' leaves approved=False

    return applications


def _send_email(
    config: Config,
    company: Company,
    cover_letter_pdf: Path,
) -> None:
    """Send application email with CV and cover letter attached."""
    msg = email.message.EmailMessage()
    msg["From"] = config.email
    msg["To"] = company.contact_email
    msg["Subject"] = f"Application — {config.name}"
    msg.set_content(
        f"Dear Hiring Manager,\n\n"
        f"Please find attached my application for a position at {company.name}.\n\n"
        f"Best regards,\n{config.name}"
    )

    # Attach cover letter
    cover_letter_data = cover_letter_pdf.read_bytes()
    msg.add_attachment(
        cover_letter_data,
        maintype="application",
        subtype="pdf",
        filename=f"Cover_Letter_{company.name}.pdf",
    )

    # Attach CV if configured
    if config.cv_path:
        cv_path = Path(config.cv_path)
        if cv_path.exists():
            cv_data = cv_path.read_bytes()
            msg.add_attachment(
                cv_data,
                maintype="application",
                subtype="pdf",
                filename=cv_path.name,
            )

    # Send
    smtp = config.smtp
    with smtplib.SMTP(smtp.host, smtp.port) as server:
        if smtp.use_tls:
            server.starttls()
        server.login(smtp.username, smtp.password)
        server.send_message(msg)


def _submit_form(company: Company, cover_letter_pdf: Path, config: Config) -> None:
    """Submit application via web form using Playwright."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)  # Visible so user can verify
        page = browser.new_page()
        page.goto(company.form_url)

        # Try to fill common form fields
        field_mappings = [
            (["name", "your-name", "full-name", "naam"], config.name),
            (["email", "e-mail", "your-email"], config.email),
            (
                ["subject", "onderwerp", "betreff"],
                f"Application — {config.name}",
            ),
            (
                ["message", "bericht", "nachricht", "comments", "body"],
                f"Dear Hiring Manager,\n\nI am writing to express my interest in opportunities at {company.name}. "
                f"Please find my CV and cover letter attached.\n\nBest regards,\n{config.name}",
            ),
        ]

        for identifiers, value in field_mappings:
            for ident in identifiers:
                # Try by name, placeholder, or label
                for selector in [
                    f'input[name*="{ident}" i]',
                    f'textarea[name*="{ident}" i]',
                    f'input[placeholder*="{ident}" i]',
                    f'textarea[placeholder*="{ident}" i]',
                ]:
                    try:
                        element = page.query_selector(selector)
                        if element:
                            element.fill(value)
                            break
                    except Exception:
                        continue

        # Try to upload files
        file_inputs = page.query_selector_all('input[type="file"]')
        for file_input in file_inputs:
            try:
                files = [str(cover_letter_pdf)]
                if config.cv_path and Path(config.cv_path).exists():
                    files.append(config.cv_path)
                file_input.set_input_files(files)
            except Exception:
                pass

        # Screenshot before submit
        screenshot_dir = Path.home() / ".jobster" / "screenshots"
        screenshot_dir.mkdir(parents=True, exist_ok=True)
        safe_name = "".join(c if c.isalnum() else "_" for c in company.name)
        page.screenshot(path=str(screenshot_dir / f"{safe_name}.png"))

        # Wait for user to verify and submit manually
        console.print(
            f"[yellow]Form filled for {company.name}. "
            f"Please review and submit manually in the browser.[/yellow]"
        )
        console.print("Press Enter when done...")
        input()

        browser.close()


def run_apply(
    country: str | None = None,
    limit: int | None = None,
    dry_run: bool = False,
) -> None:
    """Main application pipeline."""
    config = Config.load()
    init_db()
    conn = get_connection()

    # Get pending companies
    companies = get_companies(conn, status="NEW", country=country, limit=limit)
    # Filter to those with at least email or form
    companies = [c for c in companies if c.contact_email or c.form_url]

    if not companies:
        console.print("[yellow]No pending companies with contact info found.[/yellow]")
        conn.close()
        return

    console.print(f"Found [bold]{len(companies)}[/bold] companies to apply to.\n")

    if not config.gemini_api_key:
        console.print("[red]Gemini API key not configured. Run: jobster config[/red]")
        conn.close()
        return

    # Prepare applications (generate company-specific text)
    with console.status("Generating cover letter text..."):
        applications = _prepare_applications(companies, config)

    # Batch review
    applications = _batch_review(applications)
    approved = [a for a in applications if a["approved"]]

    if not approved:
        console.print("[yellow]No applications approved.[/yellow]")
        conn.close()
        return

    console.print(f"\n[bold]{len(approved)}[/bold] applications approved.")

    if dry_run:
        console.print("[yellow]Dry run — skipping sending.[/yellow]")
        # Still render PDFs in dry run mode
        template_path = config.template_path
        if template_path:
            for app in approved:
                company = app["company"]
                try:
                    pdf = render_cover_letter(
                        template_path,
                        company_name=company.name,
                        contact_person=None,
                        company_specific_text=app["company_text"],
                        date=date.today().isoformat(),
                        country=company.country,
                        applicant_name=config.name,
                    )
                    console.print(f"  Generated: {pdf}")
                except Exception as e:
                    console.print(f"  [red]Failed to render PDF for {company.name}: {e}[/red]")
        conn.close()
        return

    # Send applications
    template_path = config.template_path
    if not template_path:
        console.print("[red]Template path not configured. Run: jobster config[/red]")
        conn.close()
        return

    for app in approved:
        company = app["company"]
        console.print(f"\nProcessing: [bold]{company.name}[/bold]")

        try:
            # Render cover letter
            pdf = render_cover_letter(
                template_path,
                company_name=company.name,
                contact_person=None,
                company_specific_text=app["company_text"],
                date=date.today().isoformat(),
                country=company.country,
                applicant_name=config.name,
            )
            console.print(f"  Cover letter: {pdf}")

            if company.contact_email:
                _send_email(config, company, pdf)
                console.print(f"  [green]Email sent to {company.contact_email}[/green]")
                record_application(
                    conn,
                    company_id=company.id,
                    method="email",
                    cover_letter_path=str(pdf),
                )
            elif company.form_url:
                _submit_form(company, pdf, config)
                console.print(f"  [green]Form submitted at {company.form_url}[/green]")
                record_application(
                    conn,
                    company_id=company.id,
                    method="form",
                    cover_letter_path=str(pdf),
                )

            update_company_status(conn, company.id, "APPLIED")

        except Exception as e:
            console.print(f"  [red]Failed: {e}[/red]")
            update_company_status(conn, company.id, "ERROR")

    conn.close()
    console.print("\n[bold green]All done![/bold green]")
