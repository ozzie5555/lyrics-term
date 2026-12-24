"""Search screen: type a song, pick a result, lyrics + audio start."""
from __future__ import annotations
from typing import Any
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import DataTable, Footer, Input, Static
from textual import work
from ..errors import LirikError
from ..lyrics import lrclib
from .picker import row_for

class SearchScreen(ModalScreen[dict[str, Any] | None]):
    BINDINGS = [Binding("escape", "cancel", "Tutup")]
    CSS = """
    SearchScreen { align: center middle; }
    #search-box { width: 90%; max-width: 100; height: 80%; padding: 1 2; border: round $accent; background: $surface; }
    #search-title { text-style: bold; padding: 0 0 1 0; }
    #search-input { margin: 0 0 1 0; }
    #search-table { height: 1fr; }
    #search-hint { color: $text-muted; padding: 1 0 0 0; }
    """
    def __init__(self) -> None:
        super().__init__()
        self.results: list[dict[str, Any]] = []
    def compose(self) -> ComposeResult:
        with Vertical(id="search-box"):
            yield Static("🎵 Cari lagu", id="search-title")
            yield Input(placeholder="Judul lagu atau artis, lalu Enter…", id="search-input")
            yield DataTable(id="search-table", cursor_type="row", zebra_stripes=True)
            yield Static("Enter cari · ↑/↓ pilih · Enter di hasil putar · Esc tutup", id="search-hint")
        yield Footer()
    def on_mount(self) -> None:
        table = self.query_one("#search-table", DataTable)
        table.add_columns("Judul", "Artis", "Album", "Durasi", "Sync")
        self.query_one("#search-input", Input).focus()
    def action_cancel(self) -> None:
        self.dismiss(None)
    def on_input_submitted(self, event: Input.Submitted) -> None:
        q = event.value.strip()
        if q:
            self.query_one("#search-hint", Static).update(f"Mencari “{q}”…")
            self._search(q)
    @work(thread=True, exclusive=True)
    def _search(self, q: str) -> None:
        try:
            results = [r for r in lrclib.search_query(q, limit=20) if r.get("syncedLyrics")]
            error = ""
        except LirikError as exc:
            results, error = [], str(exc)
        self.app.call_from_thread(self._show, results, error)
    def _show(self, results, error="") -> None:
        self.results = results
        table = self.query_one("#search-table", DataTable)
        table.clear()
        for item in results:
            table.add_row(*row_for(item))
        hint = error or (f"{len(results)} hasil berlirik sinkron" if results else "Tidak ada hasil berlirik sinkron, coba kata lain")
        self.query_one("#search-hint", Static).update(hint)
        if results:
            table.focus()
    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        idx = event.cursor_row
        if 0 <= idx < len(self.results):
            self.dismiss(self.results[idx])
