"""Now Playing screen: one track, one lyric view, sync driven by the audio clock."""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal
from textual.widgets import Footer, Header, Static

from ..audio.mpv import Player, create_player
from ..errors import LirikError
from ..lrc import index_at
from ..lrc import parse
from ..lyrics import lrclib
from ..models import Lyrics, PlaybackState, Track
from textual import work
from .widgets import LyricView

TICK = 0.1
SEEK_STEP = 5.0
NUDGE_STEP = 0.25


class LirikApp(App[None]):
    """A single-track lyrics player.

    Sync rule: position comes from the audio backend, never from a wall clock.
    `offset` is the user's manual nudge for mismatched versions.
    """

    CSS = """
    Screen { layout: vertical; }
    Header { background: $boost; }
    #now-playing {
        height: 3;
        padding: 0 2;
        content-align: left middle;
        background: $panel;
    }
    #track { text-style: bold; color: $text; }
    #meta { color: $text-muted; }
    #progress { height: 1; padding: 0 2; color: $text-muted; }
    #queue { height: 1; padding: 0 2; color: $accent; }
    LyricView { padding: 1 2; }
    .lyric-line {
        padding: 0 1;
        color: $text-muted;
        width: 100%;
    }
    .lyric-line.active {
        color: $text;
        text-style: bold;
        background: $accent 20%;
    }
    #status {
        height: 1;
        padding: 0 2;
        color: $text-muted;
        background: $panel;
    }
    Footer { background: $boost; }
    """

    BINDINGS = [
        Binding("space", "toggle_pause", "Pause"),
        Binding("left", "seek_back", "-5s"),
        Binding("right", "seek_fwd", "+5s"),
        Binding("left_square_bracket", "nudge_back", "Nudge-"),
        Binding("right_square_bracket", "nudge_fwd", "Nudge+"),
        Binding("r", "reset_offset", "Reset"),
        Binding("s", "search", "Cari lagu"),
        Binding("a", "queue_add", "Antrian+"),
        Binding("n", "next_track", "Next"),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(
        self,
        track: Track | None = None,
        lyrics: Lyrics | None = None,
        audio: str | None = None,
        player: Player | None = None,
    ) -> None:
        super().__init__()
        self.track = track or Track(title='Belum ada lagu — tekan s buat cari')
        self.lyrics = lyrics or Lyrics()
        self.audio = audio
        self._player = player
        self.offset = 0.0
        self.index = -1
        self.state = PlaybackState()
        self._error: str | None = None
        self._mounted = False
        self.queue: list[dict] = []
        self._search_mode = 'play'
        self._loading = False

    # -- layout --------------------------------------------------------

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id="now-playing"):
            yield Static(str(self.track), id="track")
        yield Static("", id="meta")
        yield Static("", id="progress")
        yield Static("", id="queue")
        yield LyricView(self.lyrics.lines, id="lyrics")
        yield Static("", id="status")
        yield Footer()

    def on_mount(self) -> None:
        source = self.lyrics.source or "unknown"
        kind = "synced" if self.lyrics.synced else "plain"
        self.query_one("#meta", Static).update(
            f"{kind} · {len(self.lyrics.lines)} lines · source: {source}"
        )
        if self.audio and self._player is None:
            try:
                self._player = create_player()
            except LirikError as exc:
                self._error = str(exc)
        if self._player and self.audio:
            try:
                self._player.play(self.audio)
            except LirikError as exc:
                self._error = str(exc)
        self.set_interval(TICK, self._tick)
        self._mounted = True
        self._tick()
        if not self.lyrics.lines:
            self.action_search()

    # -- sync loop -----------------------------------------------------

    def _tick(self) -> None:
        # A timer can fire before the tree mounts or after it tears down.
        if not self._mounted:
            return
        if self._player:
            try:
                self.state = self._player.state()
            except LirikError as exc:
                self._error = str(exc)
        if self.state.ended and self.queue and not self._loading:
            self.action_next_track()
            return
        position = max(0.0, self.state.position + self.offset)
        index = index_at(self.lyrics.lines, position)
        if index != self.index:
            self.index = index
            try:
                self.query_one("#lyrics", LyricView).active_index = index
            except Exception:
                return
        self._render_status(position)

    def _render_status(self, position: float) -> None:
        if len(self.screen_stack) > 1:
            return
        total = self.state.duration or self.lyrics.last_time
        bar = self._bar(self.state.progress)
        flag = "paused" if self.state.paused else "playing"
        if self._error:
            flag = "error"
        mood = "♪" if not self.state.paused else "‖"
        parts = [
            f"{mood} {flag}",
            f"{self._clock(position)} / {self._clock(total)}",
            bar,
            f"vol {self.state.volume}",
            f"offset {self.offset:+.2f}s",
        ]
        if self._error:
            parts.append(f"⚠ {self._error}")
        self.query_one("#status", Static).update("  ".join(parts))

        current = self.index
        if 0 <= current < len(self.lyrics.lines):
            preview = self.lyrics.lines[current].text
        else:
            preview = "…"
        self.query_one("#progress", Static).update(f"▶ {preview}")

    @staticmethod
    def _bar(ratio: float, width: int = 20) -> str:
        filled = int(round(ratio * width))
        filled = max(0, min(width, filled))
        return "█" * filled + "░" * (width - filled)

    @staticmethod
    def _clock(seconds: float) -> str:
        seconds = max(0, int(seconds))
        return f"{seconds // 60:02d}:{seconds % 60:02d}"

    # -- actions -------------------------------------------------------

    def on_key(self, event) -> None:
        # Fallback: some layouts report +/- differently than the binding names.
        if len(self.screen_stack) > 1:
            return
        if event.character in ("+", "="):
            self.action_vol_up(); event.stop()
        elif event.character in ("-", "_"):
            self.action_vol_down(); event.stop()
        elif event.character == "r":
            self.action_reset_offset(); event.stop()

    def action_toggle_pause(self) -> None:
        if self._player:
            self._player.toggle_pause()

    def action_seek_back(self) -> None:
        if self._player:
            self._player.seek(-SEEK_STEP)

    def action_seek_fwd(self) -> None:
        if self._player:
            self._player.seek(SEEK_STEP)

    def action_vol_up(self) -> None:
        if self._player:
            self._player.set_volume(self.state.volume + 10)
            self.state.volume = min(130, self.state.volume + 10)
            self._tick()

    def action_vol_down(self) -> None:
        if self._player:
            self._player.set_volume(self.state.volume - 10)
            self.state.volume = max(0, self.state.volume - 10)
            self._tick()

    def action_nudge_back(self) -> None:
        self.offset = round(self.offset - NUDGE_STEP, 2)

    def action_nudge_fwd(self) -> None:
        self.offset = round(self.offset + NUDGE_STEP, 2)

    def action_reset_offset(self) -> None:
        # Reset = offset nol + lagu balik ke awal
        self.offset = 0.0
        self.index = -1
        if self._player:
            self._player.seek(0, relative=False)
            self.state.position = 0.0
        self._tick()

    def action_search(self) -> None:
        self._search_mode = 'play'
        from .search import SearchScreen
        self.push_screen(SearchScreen(), callback=self._picked)

    def action_queue_add(self) -> None:
        self._search_mode = 'queue'
        from .search import SearchScreen
        self.push_screen(SearchScreen(), callback=self._picked)

    def action_next_track(self) -> None:
        if not self.queue:
            self.query_one("#queue", Static).update("Antrian kosong — tekan a buat nambah lagu")
            return
        item = self.queue.pop(0)
        self._render_queue()
        self._loading = True
        self.query_one("#status", Static).update("Lagu berikutnya… download audio")
        self._load(item)

    def _render_queue(self) -> None:
        if not self.queue:
            text = ""
        else:
            names = " → ".join(f"{i.get('trackName')} — {i.get('artistName')}" for i in self.queue[:3])
            extra = f" (+{len(self.queue)-3} lagi)" if len(self.queue) > 3 else ""
            text = f"⏭ Antrian ({len(self.queue)}): {names}{extra}"
        try:
            self.query_one("#queue", Static).update(text)
        except Exception:
            pass

    def _picked(self, item) -> None:
        if not item:
            return
        if self._search_mode == 'queue' and self.lyrics.lines:
            self.queue.append(item)
            self._render_queue()
            return
        self._error = None
        self._loading = True
        self.query_one("#status", Static).update("Menyiapkan lagu… download audio dari YouTube")
        self._load(item)

    @work(thread=True, exclusive=True)
    def _load(self, item) -> None:
        from ..audio.youtube import download
        track = lrclib.track_from_item(item)
        lyrics = parse(str(item.get("syncedLyrics") or ""), track=track, source="lrclib")
        audio, error = None, None
        try:
            audio = download(track)
        except Exception as exc:
            error = str(exc)
        self.app.call_from_thread(self._start, track, lyrics, audio, error)

    def _start(self, track, lyrics, audio, error) -> None:
        self._loading = False
        self.track, self.lyrics, self.audio = track, lyrics, audio
        self.index = -1
        self.offset = 0.0
        self.state = PlaybackState()
        self.query_one("#track", Static).update(str(track))
        self.query_one("#meta", Static).update(f"synced \u00b7 {len(lyrics.lines)} lines \u00b7 source: lrclib")
        self.query_one("#lyrics", LyricView).set_lines(lyrics.lines)
        if audio:
            try:
                if self._player is None:
                    self._player = create_player()
                self._player.play(audio)
            except LirikError as exc:
                self._error = str(exc)
        elif error:
            self._error = error
        self._tick()

    def on_unmount(self) -> None:
        if self._player:
            self._player.close()
