"""Picker screen: choose the right version when LRCLIB returns several matches."""

from __future__ import annotations

from typing import Any

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import DataTable, Footer, Static


def row_for(item: dict[str, Any]) -> tuple[str, str, str, str, str]:
    """Human-readable columns for one LRCLIB search hit."""
    title = str(item.get("trackName") or "?")
    artist = str(item.get("artistName") or "?")
    album = str(item.get("albumName") or "—")
    duration = item.get("duration")
    clock = "—"
    if isinstance(duration, (int, float)) and duration > 0:
        total = int(duration)
        clock = f"{total // 60}:{total % 60:02d}"
    synced = "✓" if item.get("syncedLyrics") else "·"
    return title, artist, album, clock, synced


class PickerScreen(ModalScreen[dict[str, Any] | None]):
    """Modal list of candidate versions. Dismisses with the chosen item or None."""

    BINDINGS = [
        Binding("escape", "cancel", "Batal"),
    ]

    CSS = """
    PickerScreen { align: center middle; }
    #picker-box {
        width: 90%;
        max-width: 100;
        height: auto;
        max-height: 80%;
        padding: 1 2;
        border: round $accent;
        background: $surface;
    }
    #picker-title { text-style: bold; padding: 0 0 1 0; }
    #picker-hint { color: $text-muted; padding: 1 0 0 0; }
    #picker-table { height: auto; max-height: 22; }
    """

    def __init__(self, candidates: list[dict[str, Any]]) -> None:
        super().__init__()
        self.candidates = candidates

    def compose(self) -> ComposeResult:
        with Vertical(id="picker-box"):
            yield Static("Pilih versi lagu", id="picker-title")
            yield DataTable(id="picker-table", cursor_type="row", zebra_stripes=True)
            yield Static("↑/↓ pilih · Enter pakai · Esc batal", id="picker-hint")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#picker-table", DataTable)
        table.add_columns("Judul", "Artis", "Album", "Durasi", "Sync")
        for item in self.candidates:
            table.add_row(*row_for(item))
        if self.candidates:
            table.focus()

    def _selected(self) -> dict[str, Any] | None:
        table = self.query_one("#picker-table", DataTable)
        index = table.cursor_row
        if 0 <= index < len(self.candidates):
            return self.candidates[index]
        return None

    def action_cancel(self) -> None:
        self.dismiss(None)

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        chosen = self._selected()
        if chosen is not None:
            self.dismiss(chosen)


class PickerApp(App[dict[str, Any] | None]):
    """Standalone app so a version can be picked before the player starts."""

    def __init__(self, candidates: list[dict[str, Any]]) -> None:
        super().__init__()
        self.candidates = candidates

    def on_mount(self) -> None:
        self.push_screen(PickerScreen(self.candidates), callback=self._finish)

    def _finish(self, value: dict[str, Any] | None) -> None:
        self.exit(value)


def pick(candidates: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Run the picker modally and return the choice (None if cancelled)."""
    return PickerApp(candidates).run()
