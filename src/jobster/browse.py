"""Interactive TUI browser for the Jobster company database."""

from __future__ import annotations

import webbrowser

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import DataTable, Footer, Header, Input, Static, Tab, Tabs

from jobster.db import Company, get_companies, get_connection, init_db, update_company_status

_FILTERS: list[tuple[str, str]] = [
    ("all", "All"),
    ("email", "Has Email"),
    ("form", "Has Form"),
    ("both", "Has Both"),
    ("none", "No Contact"),
    ("applied", "Applied"),
    ("skipped", "Skipped"),
]

_STATUS_STYLE = {
    "NEW": "cyan",
    "APPLIED": "green",
    "ERROR": "red",
    "SKIPPED": "dim",
}


class BrowseApp(App[None]):
    """Jobster company browser."""

    TITLE = "Jobster — Company Browser"
    SUB_TITLE = "o:Website  e:Email  f:Form  a:Applied  s:Skip  n:Reset  /:Search  q:Quit"

    CSS = """
    Screen { layout: vertical; }
    Tabs { height: 3; }
    #search { margin: 0 1; height: 3; }
    #table { height: 1fr; }
    #detail {
        height: 6;
        background: $surface;
        padding: 0 1;
        border-top: solid $primary-darken-2;
        color: $text;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("o", "open_url", "Website"),
        Binding("e", "open_email", "Email"),
        Binding("f", "open_form", "Form"),
        Binding("a", "mark_applied", "Applied"),
        Binding("s", "mark_skipped", "Skip"),
        Binding("n", "mark_new", "Reset"),
        Binding("r", "refresh", "Refresh", show=False),
        Binding("/", "focus_search", "Search", show=False),
        Binding("escape", "blur_search", "Back", show=False),
    ]

    def __init__(self, country: str | None = None) -> None:
        super().__init__()
        self._country = country
        self._filter = "all"
        self._search = ""
        self._companies: list[Company] = []

    def compose(self) -> ComposeResult:
        yield Header()
        yield Tabs(*[Tab(label, id=f"tab-{key}") for key, label in _FILTERS])
        yield Input(
            placeholder="Type to search by name or description…  (press / to focus)",
            id="search",
        )
        yield DataTable(id="table", cursor_type="row", zebra_stripes=True)
        yield Static("", id="detail")
        yield Footer()

    def on_mount(self) -> None:
        self._reload()

    # ── data ────────────────────────────────────────────────────────────────

    def _load_companies(self) -> list[Company]:
        conn = get_connection()
        companies = get_companies(conn, country=self._country)
        conn.close()

        f = self._filter
        s = self._search.lower()

        result = []
        for c in companies:
            if f == "email" and not c.contact_email:
                continue
            if f == "form" and not c.form_url:
                continue
            if f == "both" and not (c.contact_email and c.form_url):
                continue
            if f == "none" and (c.contact_email or c.form_url):
                continue
            if f == "applied" and c.status != "APPLIED":
                continue
            if f == "skipped" and c.status != "SKIPPED":
                continue
            if s and s not in (c.name or "").lower() and s not in (c.description or "").lower():
                continue
            result.append(c)

        return result

    def _reload(self) -> None:
        table = self.query_one("#table", DataTable)
        prev_row = table.cursor_row

        self._companies = self._load_companies()
        table.clear(columns=True)
        table.add_columns("Name", "Country", "Email", "Form", "Status", "Discovered")

        for c in self._companies:
            style = _STATUS_STYLE.get(c.status, "white")
            table.add_row(
                c.name or "—",
                c.country or "—",
                "✓" if c.contact_email else "",
                "✓" if c.form_url else "",
                f"[{style}]{c.status}[/{style}]",
                (c.created_at or "")[:10],
            )

        if self._companies:
            table.move_cursor(row=min(prev_row, len(self._companies) - 1))

        self._refresh_detail()

    # ── detail panel ────────────────────────────────────────────────────────

    def _current(self) -> Company | None:
        table = self.query_one("#table", DataTable)
        row = table.cursor_row
        if self._companies and 0 <= row < len(self._companies):
            return self._companies[row]
        return None

    def _refresh_detail(self) -> None:
        detail = self.query_one("#detail", Static)
        c = self._current()
        if not c:
            detail.update("[dim]No company selected.[/dim]")
            return

        parts: list[str] = []
        if c.description:
            desc = c.description[:200].replace("\n", " ")
            if len(c.description) > 200:
                desc += "…"
            parts.append(f"[dim]Desc:[/dim]  {desc}")
        parts.append(f"[dim]URL:[/dim]   {c.url}")
        if c.contact_email:
            parts.append(f"[dim]Email:[/dim] {c.contact_email}")
        if c.form_url:
            parts.append(f"[dim]Form:[/dim]  {c.form_url}")
        if c.applied_at:
            parts.append(f"[dim]Applied:[/dim] {c.applied_at[:10]}")

        detail.update("\n".join(parts))

    # ── events ───────────────────────────────────────────────────────────────

    def on_data_table_cursor_moved(self) -> None:
        self._refresh_detail()

    def on_tabs_tab_activated(self, event: Tabs.TabActivated) -> None:
        if event.tab and event.tab.id:
            self._filter = event.tab.id.removeprefix("tab-")
            self._reload()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id == "search":
            self._search = event.value
            self._reload()

    # ── actions ──────────────────────────────────────────────────────────────

    def action_open_url(self) -> None:
        c = self._current()
        if c:
            webbrowser.open(c.url)

    def action_open_email(self) -> None:
        c = self._current()
        if c and c.contact_email:
            webbrowser.open(f"mailto:{c.contact_email}")

    def action_open_form(self) -> None:
        c = self._current()
        if c and c.form_url:
            webbrowser.open(c.form_url)

    def _set_status(self, status: str) -> None:
        c = self._current()
        if c and c.id is not None:
            conn = get_connection()
            update_company_status(conn, c.id, status)
            conn.close()
            self._reload()

    def action_mark_applied(self) -> None:
        self._set_status("APPLIED")

    def action_mark_skipped(self) -> None:
        self._set_status("SKIPPED")

    def action_mark_new(self) -> None:
        self._set_status("NEW")

    def action_refresh(self) -> None:
        self._reload()

    def action_focus_search(self) -> None:
        self.query_one("#search", Input).focus()

    def action_blur_search(self) -> None:
        inp = self.query_one("#search", Input)
        if inp.value:
            inp.value = ""
        else:
            self.query_one("#table", DataTable).focus()


def run_browse(country: str | None = None) -> None:
    init_db()
    BrowseApp(country=country).run()
