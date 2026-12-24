"""mpv backend driven by JSON IPC, so lyric timing follows the real audio clock."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path

from ..errors import AudioError
from ..models import PlaybackState

STARTUP_TIMEOUT = 6.0


class Player:
    """Interface every backend implements. UI only ever talks to this."""

    def play(self, path: str) -> None: ...
    def pause(self) -> None: ...
    def resume(self) -> None: ...
    def toggle_pause(self) -> bool: ...
    def seek(self, seconds: float, *, relative: bool = True) -> None: ...
    def set_volume(self, level: int) -> None: ...
    def state(self) -> PlaybackState: ...
    def close(self) -> None: ...

    @property
    def name(self) -> str:
        return type(self).__name__


class MpvPlayer(Player):
    """Controls an mpv process over its IPC socket.

    Why IPC instead of libmpv bindings: no extra dependency, and mpv stays the
    authority on playback position. That removes the drift the old script had.
    """

    def __init__(self, binary: str | None = None) -> None:
        self._binary = binary or shutil.which("mpv") or ""
        if not self._binary:
            raise AudioError(
                "mpv tidak ditemukan.",
                hint="install dulu: sudo apt install mpv",
            )
        self._proc: subprocess.Popen[bytes] | None = None
        self._sock: socket.socket | None = None
        self._buf = b""
        self._volume = 100
        self._paused = True
        self._duration: float | None = None
        self._last_position = 0.0
        self._last_ended = False
        self._tmpdir: str | None = None

    # -- lifecycle -----------------------------------------------------

    def _ensure(self) -> None:
        if self._proc and self._proc.poll() is None:
            return
        self._tmpdir = tempfile.mkdtemp(prefix="lirik-mpv-")
        sock_path = str(Path(self._tmpdir) / "ipc.sock")
        self._proc = subprocess.Popen(
            [
                self._binary,
                "--no-video",
                "--no-terminal",
                "--idle=yes",
                "--really-quiet",
                f"--input-ipc-server={sock_path}",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        deadline = time.monotonic() + STARTUP_TIMEOUT
        while time.monotonic() < deadline:
            if Path(sock_path).exists():
                try:
                    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    sock.settimeout(2.0)
                    sock.connect(sock_path)
                    self._sock = sock
                    return
                except OSError:
                    sock.close()
            if self._proc.poll() is not None:
                break
            time.sleep(0.05)

        self._cleanup()
        raise AudioError(
            "Gagal menyambung ke mpv.",
            hint="coba jalankan mpv manual untuk memastikan bisa jalan",
        )

    def _cleanup(self) -> None:
        if self._sock:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        if self._proc and self._proc.poll() is None:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=2)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    self._proc.kill()
                except OSError:
                    pass
        self._proc = None
        if self._tmpdir:
            shutil.rmtree(self._tmpdir, ignore_errors=True)
            self._tmpdir = None

    # -- IPC -----------------------------------------------------------

    def _command(self, *args: object) -> dict | None:
        if not self._sock:
            return None
        payload = json.dumps({"command": list(args), "request_id": 1}) + "\n"
        try:
            self._sock.sendall(payload.encode("utf-8"))
        except OSError:
            return None

        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline:
            try:
                chunk = self._sock.recv(65536)
            except (socket.timeout, TimeoutError):
                return None
            except OSError:
                return None
            if not chunk:
                return None
            self._buf += chunk
            while b"\n" in self._buf:
                raw, _, self._buf = self._buf.partition(b"\n")
                try:
                    message = json.loads(raw)
                except json.JSONDecodeError:
                    continue
                if message.get("request_id") == 1:
                    return message
        return None

    def _property(self, name: str) -> object | None:
        reply = self._command("get_property", name)
        if not reply or reply.get("error") != "success":
            return None
        return reply.get("data")

    # -- Player interface ----------------------------------------------

    def play(self, path: str) -> None:
        if not os.path.exists(path):
            raise AudioError(f"File audio tidak ada: {path}")
        self._ensure()
        self._last_ended = False
        self._last_position = 0.0
        self._paused = False
        self._command("loadfile", os.path.abspath(path), "replace")
        self.set_volume(self._volume)

    def pause(self) -> None:
        self._command("set_property", "pause", True)
        self._paused = True

    def resume(self) -> None:
        self._command("set_property", "pause", False)
        self._paused = False

    def toggle_pause(self) -> bool:
        if self._paused:
            self.resume()
        else:
            self.pause()
        return self._paused

    def seek(self, seconds: float, *, relative: bool = True) -> None:
        mode = "relative" if relative else "absolute"
        self._command("seek", seconds, mode)

    def set_volume(self, level: int) -> None:
        self._volume = max(0, min(130, int(level)))
        self._command("set_property", "volume", self._volume)

    def state(self) -> PlaybackState:
        if not self._sock:
            return PlaybackState()
        position = self._property("time-pos")
        if isinstance(position, (int, float)):
            self._last_position = float(position)
        duration = self._property("duration")
        if isinstance(duration, (int, float)) and duration > 0:
            self._duration = float(duration)
        idle = self._property("idle-active")
        paused = self._property("pause")
        if isinstance(paused, bool):
            self._paused = paused
        ended = bool(idle) and self._last_position > 0
        return PlaybackState(
            position=self._last_position,
            duration=self._duration,
            paused=self._paused,
            volume=self._volume,
            ended=ended,
        )

    def close(self) -> None:
        self._command("quit")
        self._cleanup()


def create_player() -> Player:
    """Best available backend. mpv is required for now; ffplay has no IPC."""
    if shutil.which("mpv"):
        return MpvPlayer()
    raise AudioError(
        "Butuh mpv untuk memutar audio.",
        hint="sudo apt install mpv",
    )
