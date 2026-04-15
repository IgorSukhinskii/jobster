# Jobster

Automated job application CLI. Discovers companies via Google search, extracts
contact info using Gemini AI, generates personalised cover letters with Typst,
and helps you send applications.

## How it works

1. **Discover** — searches Google, crawls each result, finds contact pages, and
   extracts emails / application form URLs using Gemini. Results are stored in a
   local SQLite database (`~/.jobster/jobster.db`). URLs already in the database
   are skipped automatically, so you can run new searches without duplicating work.
2. **Browse** — opens an interactive browser (TUI) where you can see all
   discovered companies, filter by contact type, search by name, follow links,
   and manually mark companies as applied.
3. **Apply** — for companies with an email address: renders a personalised cover
   letter PDF, copies the email body to your clipboard, opens the letters folder,
   and tries to pre-fill your email client via a `mailto:` link. For companies
   with a web form: opens the form in a browser and auto-fills it.

State is tracked per company (`NEW` → `APPLIED` / `SKIPPED` / `ERROR`).

---

## Requirements

- Python 3.11+ (installed via uv — see setup below)
- [uv](https://docs.astral.sh/uv/) — Python package manager
- [Typst](https://typst.app) — for PDF rendering
- A Gemini API key (see below)

---

## Getting your Gemini API key

1. Go to https://aistudio.google.com/app/apikey
2. Sign in with your Google account
3. Click **Create API key** and select or create a project
4. Copy the key — it starts with `AIza`
5. Paste it when `jobster config` asks for it

The free tier is sufficient for typical usage.

---

## Setup — Windows

> **Note:** Use **Windows Terminal** (not the old `cmd.exe`) for the best
> experience. On Windows 11 it is the default terminal. On Windows 10, install it
> from the Microsoft Store (search "Windows Terminal").

### 1. Install uv

Open **PowerShell** (no admin needed) and run:

```powershell
winget install astral-sh.uv
```

If `winget` is unavailable, use the direct installer instead:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Close and reopen PowerShell so the `uv` command is on your PATH.

### 2. Install Python via uv

```powershell
uv python install 3.11
```

You do **not** need to install Python from python.org — uv handles it.

### 3. Install Typst

```powershell
winget install Typst.Typst
```

Or download the installer from https://typst.app/downloads and run it.

### 4. Download Jobster

If you have Git:

```powershell
git clone https://github.com/your-username/jobster.git
cd jobster
```

Otherwise, download the ZIP from GitHub, extract it, and open a terminal in the
extracted folder (right-click → "Open in Terminal").

### 5. Create a virtual environment and install

```powershell
uv venv
.venv\Scripts\activate
uv pip install -e .
playwright install chromium
```

After this, the `jobster` command is available whenever the virtual environment
is active. To activate it again in a future session:

```powershell
.venv\Scripts\activate
```

### 6. Configure

```powershell
jobster config
```

Enter your name, email, and Gemini API key. CV and template are optional.

### 7. Discover companies

```powershell
jobster discover "architecture firms hiring graduates"
```

### 8. Browse results

```powershell
jobster browse
```

---

## Setup — macOS / Linux

### With Nix (recommended)

```sh
nix develop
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

---

## Commands

### `jobster discover <query>`

Search Google for companies and extract contact info. URLs already in the
database are skipped automatically — run as many searches as you like.

```sh
jobster discover "architecture firms hiring graduates"
jobster discover "software studios amsterdam" --country NL --num-results 50
jobster discover "design agencies london" --reprocess   # re-crawl known URLs
```

| Option                | Default | Description                                       |
| --------------------- | ------- | ------------------------------------------------- |
| `--country`, `-c`     | —       | Tag discovered companies with a country           |
| `--num-results`, `-n` | `30`    | Number of Google results to process               |
| `--reprocess`         | off     | Re-crawl URLs that are already in the database    |

---

### `jobster browse`

Open the interactive company browser.

```sh
jobster browse
jobster browse --country NL
```

| Key         | Action                                          |
| ----------- | ----------------------------------------------- |
| `↑` / `↓`  | Move between companies                          |
| `o`         | Open company website in browser                 |
| `e`         | Open email client (mailto:)                     |
| `f`         | Open application form in browser                |
| `a`         | Mark selected company as **Applied**            |
| `s`         | Mark selected company as **Skipped**            |
| `n`         | Reset selected company to **New**               |
| `/`         | Focus search box                                |
| `Escape`    | Clear search / return to table                  |
| `r`         | Refresh from database                           |
| `q`         | Quit                                            |

Filter tabs across the top let you quickly see companies that have an email,
a form, both, neither, or a specific status.

---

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

For each approved company with an email address the tool:

1. Renders a cover letter PDF via Typst (saved to `~/.jobster/letters/`)
2. Prints the full email details (to, subject, body, attachments)
3. Copies the email body to your clipboard
4. Opens the letters folder so you can attach the PDF manually
5. Tries to open your email client with recipient and subject pre-filled

For companies with a web form, it opens the form in Chromium and auto-fills
common fields, then waits for you to review and submit manually.

---

### `jobster status`

Show all tracked companies and their current status.

```sh
jobster status
jobster status --country NL
```

Statuses: `NEW` · `APPLIED` · `SKIPPED` · `ERROR`

---

### `jobster export`

Dump the database to stdout.

```sh
jobster export                  # CSV (default)
jobster export --format json
jobster export --format csv > companies.csv
```

---

### `jobster config`

Re-run the interactive configuration wizard.

---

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

---

## Data storage

| Path                      | Contents                                  |
| ------------------------- | ----------------------------------------- |
| `~/.jobster/config.toml`  | Configuration                             |
| `~/.jobster/jobster.db`   | SQLite database of companies              |
| `~/.jobster/letters/`     | Generated PDF cover letters               |
| `~/.jobster/screenshots/` | Screenshots taken before form submissions |
