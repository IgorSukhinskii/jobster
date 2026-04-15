"""Typst template rendering for cover letters."""

from __future__ import annotations

import subprocess
from pathlib import Path

from jobster.config import CONFIG_DIR

OUTPUT_DIR = CONFIG_DIR / "letters"


def _get_bundled_template_path() -> Path:
    return Path(__file__).parent / "templates" / "cover_letter.typ"


def render_cover_letter(
    template_path: str | None,
    *,
    company_name: str,
    contact_person: str | None,
    company_specific_text: str,
    date: str,
    country: str | None,
    applicant_name: str,
) -> Path:
    """Render a Typst template to PDF with the given variables.

    Returns the path to the generated PDF.
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Read template
    resolved = Path(template_path) if template_path else _get_bundled_template_path()
    template = resolved.read_text()

    # Replace variables
    replacements = {
        "#company_name": company_name,
        "#contact_person": contact_person or "Hiring Manager",
        "#company_specific_text": company_specific_text,
        "#date": date,
        "#country": country or "",
        "#applicant_name": applicant_name,
    }
    filled = template
    for var, value in replacements.items():
        filled = filled.replace(var, value)

    # Write filled template to temp file
    safe_name = "".join(c if c.isalnum() or c in "-_ " else "_" for c in company_name)
    typ_path = OUTPUT_DIR / f"{safe_name}.typ"
    pdf_path = OUTPUT_DIR / f"{safe_name}.pdf"

    typ_path.write_text(filled)

    # Render with Typst CLI
    result = subprocess.run(
        ["typst", "compile", str(typ_path), str(pdf_path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Typst compilation failed: {result.stderr}")

    # Clean up .typ file
    typ_path.unlink(missing_ok=True)

    return pdf_path
