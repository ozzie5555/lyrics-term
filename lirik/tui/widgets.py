"""The lyric list widget: highlights the active line and keeps it centred."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import ScrollableContainer
from textual.reactive import reactive
from textual.widgets import Static
from textual.widget import Widget

from ..models import LyricLine


class LyricView(Widget):
    """Renders lyrics with the active line highlighted.

    The heavy lifting of which line is active is done by `lrc.index_at`;
    this widget only reflects state and keeps the active line in view.
    """

    DEFAULT_CSS = """
    LyricView {
        height: 1fr;
        width: 100%;
    }
    """

    active_index: reactive[int] = reactive(-1)

    def __init__(self, lines: tuple[LyricLine, ...] = (), **kwargs) -> None:
        super().__init__(**kwargs)
        self._lines = lines
        self._rendered = -1

    def compose(self) -> ComposeResult:
        with ScrollableContainer(id="lyrics-scroll"):
            for line in self._lines:
                text = line.text if line.text else " "
                yield Static(text, classes="lyric-line", markup=False)

    def set_lines(self, lines: tuple[LyricLine, ...]) -> None:
        self._lines = lines
        self._rendered = -1
        self.refresh(recompose=True)
        self.active_index = -1
        self.watch_active_index(-1)

    def watch_active_index(self, index: int) -> None:
        if index == self._rendered:
            return
        lines = self.query(".lyric-line")
        previous = self._rendered
        self._rendered = index

        if 0 <= previous < len(lines):
            lines[previous].remove_class("active")
        if 0 <= index < len(lines):
            node = lines[index]
            node.add_class("active")
            try:
                node.scroll_visible(animate=False, top=True)
            except Exception:
                pass
