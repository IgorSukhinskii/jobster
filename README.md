# Jobster

Automated job application CLI. Discovers companies via Google search, extracts
contact info using Gemini AI, generates personalised cover letters with Typst,
and prepares applications for sending.

## How it works

1. **Discover** — searches Google, crawls each result, finds contact pages, and
   extracts emails / application form URLs using Gemini. Results are stored in a
   local SQLite database (`~/.jobster/jobster.db`).
2. **Apply** — pulls `NEW` companies from the database, generates
   company-specific cover letter text with Gemini, lets you review each one
   interactively, renders a PDF with Typst, then copies the email body to your
   clipboard, opens the letters folder, and tries to pre-fill your email client
   via a `mailto:` link — or fills the web form with Playwright.

State is tracked per company (`NEW` → `APPLIED` / `SKIPPED` / `ERROR`).

## Requirements

- Python 3.11+
- [Typst](https://typst.app) (for PDF rendering)
- A Gemini API key (see below)

## Getting your Gemini API key

1. Go to https://aistudio.google.com/app/apikey
2. Sign in with your Google account
3. Click **Create API key** and select or create a project
4. Copy the key — it starts with `AIza`
5. Paste it when `jobster config` asks for it

The free tier is sufficient for typical usage.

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
- Path to your CV PDF *(optional)*
- Path to a custom Typst cover letter template *(optional — uses the built-in default if blank)*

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

- Renders a cover letter PDF via Typst (saved to `~/.jobster/letters/`)
- Prints the email details (to, subject, body, attachments)
- Copies the email body to your clipboard
- Opens the letters folder so you can attach the PDF
- Tries to open your email client with recipient and subject pre-filled via `mailto:`, **or**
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

A built-in default template is included and used automatically. To customise it,
copy `src/jobster/templates/cover_letter.typ`, edit it, and point
`template_path` in your config to the new file.

Variables injected at render time:

| Variable                 | Value                                        |
| ------------------------ | -------------------------------------------- |
| `#date`                  | Today's date                                 |
| `#company_name`          | Company name                                 |
| `#contact_person`        | Contact person (or "Hiring Manager")         |
| `#country`               | Country tag                                  |
| `#company_specific_text` | Gemini-generated paragraph about the company |
| `#applicant_name`        | Your name from config                        |

## Data storage

| Path                      | Contents                                  |
| ------------------------- | ----------------------------------------- |
| `~/.jobster/config.toml`  | Configuration                             |
| `~/.jobster/jobster.db`   | SQLite database of companies              |
| `~/.jobster/letters/`     | Generated PDF cover letters               |
| `~/.jobster/screenshots/` | Screenshots taken before form submissions |
