# Jobster

Automated job application CLI. Discovers companies via Google search, extracts
contact info using Gemini AI, generates personalised cover letters with Typst,
and sends applications by email or web form.

## How it works

1. **Discover** — searches Google, crawls each result, finds contact pages, and
   extracts emails / application form URLs using Gemini. Results are stored in a
   local SQLite database (`~/.jobster/jobster.db`).
2. **Apply** — pulls `NEW` companies from the database, generates
   company-specific cover letter text with Gemini, lets you review each one
   interactively, renders a PDF with Typst, then sends via SMTP or fills the web
   form with Playwright.

State is tracked per company (`NEW` → `APPLIED` / `SKIPPED` / `ERROR`).

## Requirements

- Python 3.11+
- [Typst](https://typst.app) (for PDF rendering)
- A [Gemini API key](https://aistudio.google.com/app/apikey)
- SMTP credentials (e.g. a Gmail app password)

## Setup

### With Nix (recommended)

```sh
nix develop        # opens a shell with uv, python3.11, and typst
uv pip install -e .
playwright install chromium
```

### Without Nix

```sh
pip install uv
uv pip install -e .
playwright install chromium
```

### Configure

```sh
jobster config
```

Prompts for:

- Your name and email
- Gemini API key
- Path to your CV (PDF)
- Path to the Typst cover letter template (see `templates/cover_letter.typ`)
- SMTP host / port / username / password

Settings are saved to `~/.jobster/config.toml`.

## Commands

### `jobster discover <query>`

Search Google for companies and extract contact info.

```sh
jobster discover "architecture firms hiring graduates"
jobster discover "software studios amsterdam" --country NL --num-results 50
```

| Option                | Default | Description                             |
| --------------------- | ------- | --------------------------------------- |
| `--country`, `-c`     | —       | Tag discovered companies with a country |
| `--num-results`, `-n` | `30`    | Number of Google results to process     |

### `jobster apply`

Interactively review and send pending applications.

```sh
jobster apply
jobster apply --country NL --limit 10
jobster apply --dry-run          # render PDFs but don't send
```

| Option            | Default | Description                                  |
| ----------------- | ------- | -------------------------------------------- |
| `--country`, `-c` | —       | Filter to companies tagged with this country |
| `--limit`, `-l`   | —       | Cap the number of companies processed        |
| `--dry-run`       | `false` | Generate cover letter PDFs without sending   |

For each approved company the tool:

- Renders a cover letter PDF via Typst (saved to `~/.jobster/cover_letters/`)
- Sends an email with the cover letter + CV attached, **or**
- Opens Chromium, auto-fills the web form, and waits for you to submit manually

### `jobster status`

Show all tracked companies and their current status.

```sh
jobster status
jobster status --country NL
```

Statuses: `NEW` · `APPLIED` · `SKIPPED` · `ERROR`

### `jobster export`

Dump the database to stdout.

```sh
jobster export                  # CSV (default)
jobster export --format json
jobster export --format csv > companies.csv
```

### `jobster config`

Re-run the interactive configuration wizard.

## Cover letter template

`templates/cover_letter.typ` is the default Typst template. Variables injected
at render time:

| Variable                 | Value                                        |
| ------------------------ | -------------------------------------------- |
| `#date`                  | Today's date                                 |
| `#company_name`          | Company name                                 |
| `#contact_person`        | Contact person (or "Hiring Manager")         |
| `#country`               | Country tag                                  |
| `#company_specific_text` | Gemini-generated paragraph about the company |
| `#applicant_name`        | Your name from config                        |

Copy and edit the template, then point `template_path` in your config to the new
file.

## Data storage

| Path                        | Contents                                  |
| --------------------------- | ----------------------------------------- |
| `~/.jobster/config.toml`    | Configuration                             |
| `~/.jobster/jobster.db`     | SQLite database of companies              |
| `~/.jobster/cover_letters/` | Generated PDF cover letters               |
| `~/.jobster/screenshots/`   | Screenshots taken before form submissions |
