"""TUI tests. State is driven by a fake player, so no audio hardware is needed."""

from __future__ import annotations

import pytest

from lirik.lrc import parse
from lirik.models import PlaybackState, Track
from lirik.tui.app import LirikApp

TRACK = Track("Test Song", "Test Artist", 200.0)

LYRICS = parse(
    "[00:00.00]first\n[00:10.00]second\n[00:20.00]third",
    track=TRACK,
    source="test",
)


class FakePlayer:
    name = "fake"

    def __init__(self) -> None:
        self.position = 0.0
        self.paused = False
        self.volume = 100
        self.seeks: list[float] = []
        self.played: str | None = None
        self.closed = False

    def play(self, path: str) -> None:
        self.played = path

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        self.paused = False

    def toggle_pause(self) -> bool:
        self.paused = not self.paused
        return self.paused

    def seek(self, seconds: float, *, relative: bool = True) -> None:
        self.seeks.append(seconds)
        self.position += seconds if relative else seconds - self.position

    def set_volume(self, level: int) -> None:
        self.volume = level

    def state(self) -> PlaybackState:
        return PlaybackState(
            position=self.position,
            duration=200.0,
            paused=self.paused,
            volume=self.volume,
        )

    def close(self) -> None:
        self.closed = True


def _app(player: FakePlayer) -> LirikApp:
    return LirikApp(track=TRACK, lyrics=LYRICS, player=player)


@pytest.mark.asyncio
async def test_app_starts_and_renders_first_line():
    player = FakePlayer()
    app = _app(player)
    async with app.run_test() as pilot:
        await pilot.pause(0.2)
        assert player.paused is False
        assert app.index == 0


@pytest.mark.asyncio
async def test_sync_follows_audio_clock():
    player = FakePlayer()
    app = _app(player)
    async with app.run_test() as pilot:
        await pilot.pause(0.2)
        assert app.index == 0

        player.position = 10.5
        await pilot.pause(0.3)
        assert app.index == 1

        player.position = 25.0
        await pilot.pause(0.3)
        assert app.index == 2


@pytest.mark.asyncio
async def test_pause_binding_toggles_player():
    player = FakePlayer()
    app = _app(player)
    async with app.run_test() as pilot:
        await pilot.pause()
        assert player.paused is False
        await pilot.press("space")
        assert player.paused is True


@pytest.mark.asyncio
async def test_seek_and_volume_bindings():
    player = FakePlayer()
    app = _app(player)
    async with app.run_test() as pilot:
        await pilot.pause()
        await pilot.press("right")
        await pilot.press("minus")
        assert player.seeks == [5.0]
        assert player.volume == 90


@pytest.mark.asyncio
async def test_nudge_offset_changes_active_line():
    player = FakePlayer()
    player.position = 10.2
    app = _app(player)
    async with app.run_test() as pilot:
        await pilot.pause(0.3)
        assert app.index == 1
        await pilot.press("left_square_bracket")
        assert app.offset == -0.25
        await pilot.press("r")
        assert app.offset == 0.0


@pytest.mark.asyncio
async def test_player_closed_on_exit():
    player = FakePlayer()
    app = _app(player)
    async with app.run_test() as pilot:
        await pilot.pause()
    assert player.closed is True
