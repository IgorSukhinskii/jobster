"""Thin wrapper around Gemini API for structured extraction tasks."""

from __future__ import annotations

from google import genai

_client: genai.Client | None = None


def get_client(api_key: str) -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=api_key)
    return _client


MODEL = "gemini-2.0-flash"


def find_contact_link(api_key: str, page_links: list[dict[str, str]]) -> str | None:
    """Given a list of {text, href} links from a page, pick the best careers/contact link.

    Returns the href or None if nothing relevant found.
    """
    client = get_client(api_key)
    links_text = "\n".join(f"- {l['text']}: {l['href']}" for l in page_links[:50])
    response = client.models.generate_content(
        model=MODEL,
        contents=f"""From the following website navigation links, identify the single best link
that leads to a careers page, jobs page, or contact page where someone could
apply for a job or send an application.

Links:
{links_text}

Reply with ONLY the href value of the best link, or "NONE" if no relevant link exists.
Do not include any explanation.""",
    )
    text = response.text.strip().strip('"').strip("'")
    if text.upper() == "NONE":
        return None
    return text


def extract_contact_info(api_key: str, page_text: str) -> dict:
    """Extract contact information from page text.

    Returns dict with keys: email, is_hr_email (bool), form_url, contact_person.
    """
    client = get_client(api_key)
    response = client.models.generate_content(
        model=MODEL,
        contents=f"""Analyze the following webpage text and extract contact information for job applications.

Page text (truncated):
{page_text[:3000]}

Reply in this exact format (use NONE for missing values):
EMAIL: <email address most likely for job applications/HR, not sales or general info>
IS_HR: <YES or NO - is this specifically an HR/recruitment/careers email?>
FORM_URL: <URL of an application/contact form if mentioned, otherwise NONE>
CONTACT_PERSON: <name of HR contact or hiring manager if mentioned, otherwise NONE>

Reply with ONLY these four lines, nothing else.""",
    )
    lines = response.text.strip().split("\n")
    result = {"email": None, "is_hr_email": False, "form_url": None, "contact_person": None}
    for line in lines:
        line = line.strip()
        if line.startswith("EMAIL:"):
            val = line.split(":", 1)[1].strip()
            if val.upper() != "NONE":
                result["email"] = val
        elif line.startswith("IS_HR:"):
            result["is_hr_email"] = "YES" in line.upper()
        elif line.startswith("FORM_URL:"):
            val = line.split(":", 1)[1].strip()
            if val.upper() != "NONE":
                result["form_url"] = val
        elif line.startswith("CONTACT_PERSON:"):
            val = line.split(":", 1)[1].strip()
            if val.upper() != "NONE":
                result["contact_person"] = val
    return result


def generate_company_text(api_key: str, company_name: str, description: str) -> str:
    """Generate 1-2 sentences of company-specific cover letter text."""
    client = get_client(api_key)
    response = client.models.generate_content(
        model=MODEL,
        contents=f"""Write 1-2 sentences for a cover letter explaining why the applicant is
interested in this specific architecture firm. Base it on the company description below.
The tone should be professional but genuine. Do not use generic flattery.

Company: {company_name}
Description: {description or "No description available — write something generic about their work."}

Reply with ONLY the 1-2 sentences, nothing else.""",
    )
    return response.text.strip()
