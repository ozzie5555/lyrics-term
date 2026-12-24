"""Duplicate-free audio test: proves mpv reports a real clock we can sync to."""

from __future__ import annotations

import shutil
import subprocess
import time

import pytest

from lirik.audio.mpv import MpvPlayer
from lirik.errors import AudioError


def _has_ffmpeg() -> bool:
    return bool(shutil.which("ffmpeg"))


@pytest.mark.skipif(not shutil.which("mpv"), reason="mpv not installed")
@pytest.mark.skipif(not _has_ffmpeg(), reason="ffmpeg needed to generate a tone")
def test_position_advances_with_real_audio(tmp_path):
    tone = tmp_path / "tone.mp3"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
         "sine=frequency=440:duration=3", "-y", str(tone)],
        check=True,
    )

    player = MpvPlayer()
    try:
        player.play(str(tone))
        time.sleep(1.2)
        first = player.state()
        time.sleep(0.8)
        second = player.state()
    finally:
        player.close()

    assert first.duration and first.duration > 2
    assert second.position > first.position, "clock must advance"
    assert second.position > 1.0


@pytest.mark.skipif(not shutil.which("mpv"), reason="mpv not installed")
def test_pause_freezes_position(tmp_path):
    tone = tmp_path / "tone.wav"
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
         "sine=frequency=440:duration=5", "-y", str(tone)],
        check=True,
    )
    player = MpvPlayer()
    try:
        player.play(str(tone))
        time.sleep(0.7)
        player.pause()
        time.sleep(0.3)
        a = player.state()
        time.sleep(0.7)
        b = player.state()
    finally:
        player.close()

    assert b.position == pytest.approx(a.position, abs=0.05)
    assert b.paused


@pytest.mark.skipif(not shutil.which("mpv"), reason="mpv not installed")
def test_missing_file_raises():
    player = MpvPlayer()
    try:
        with pytest.raises(AudioError):
            player.play("/nonexistent/nope.mp3")
    finally:
        player.close()
