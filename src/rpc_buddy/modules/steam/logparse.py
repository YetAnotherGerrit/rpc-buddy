"""Parsing Steam's console_log.txt to find out which game is running.

Steam logs one line per state change of a game's process tree::

    [2026-01-01 12:00:00] Game process added : AppID 1000001 "…"
    [2026-01-01 12:00:05] Game process updated : AppID 1000001 "…"
    [2026-01-01 13:15:00] Game process removed: AppID 1000001 "…"

Steam appends to the same file across restarts and starts a new file at some
point during a session (the old one becomes console_log.previous.txt). Every
Steam start begins with ``[…] Client version: <number>``.
"""

import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

# If the PC crashes while a game runs, Steam never logs "removed"; the next
# Steam start clears that up. If Steam isn't started again (or a game somehow
# survives a Steam restart), treat games that "run" longer than this as stopped.
MAX_RUNNING = 24 * 3600

STEAM_STARTED = "steam_started"

_LINE_RE = re.compile(
    r"^\[(?P<ts>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\] (?:"
    r"Game process (?P<kind>added|updated|removed)\s*: AppID (?P<appid>\d+)\b"
    r"|(?P<start>Client version: \d+\s*$))"
)


@dataclass(frozen=True)
class SteamEvent:
    kind: str  # "added" | "updated" | "removed" | STEAM_STARTED
    appid: str  # empty for STEAM_STARTED
    timestamp: int  # Unix seconds (Steam logs local time)


def parse_line(line: str) -> SteamEvent | None:
    m = _LINE_RE.match(line)
    if not m:
        return None
    ts = int(time.mktime(time.strptime(m["ts"], "%Y-%m-%d %H:%M:%S")))
    if m["start"]:
        return SteamEvent(kind=STEAM_STARTED, appid="", timestamp=ts)
    return SteamEvent(kind=m["kind"], appid=m["appid"], timestamp=ts)


@dataclass(frozen=True)
class RunningGame:
    appid: str
    started: int


class GameTracker:
    """Keeps track of running games; the most recently started one wins.

    Games started more than MAX_RUNNING seconds ago are ignored (see above).
    """

    def __init__(self) -> None:
        self._running: dict[str, int] = {}

    def reset(self) -> None:
        self._running.clear()

    def feed(self, event: SteamEvent) -> None:
        if event.kind == STEAM_STARTED:
            # A freshly started Steam runs no game; anything still marked as
            # running ended without a "removed" line (crash, power loss).
            self._running.clear()
        elif event.kind == "removed":
            self._running.pop(event.appid, None)
        else:
            self._running.setdefault(event.appid, event.timestamp)

    def current(self, now: float | None = None) -> RunningGame | None:
        cutoff = (time.time() if now is None else now) - MAX_RUNNING
        running = {a: t for a, t in self._running.items() if t >= cutoff}
        if not running:
            return None
        appid = max(running, key=lambda a: running[a])
        return RunningGame(appid, running[appid])


class LogFollower:
    """Reads new lines from console_log.txt, across Steam's switches to a new file.

    The first poll also replays console_log.previous.txt, in case the game was
    started before Steam switched files.
    """

    def __init__(self, path: Path) -> None:
        self._path = path
        self._file: BinaryIO | None = None
        self._inode: int | None = None
        self._buffer = b""

    def poll(self) -> list[str] | None:
        """Complete new lines; None once the log file is gone."""
        try:
            st = self._path.stat()
        except FileNotFoundError:
            return None
        data = b""
        if self._file is None:
            previous = self._path.with_name("console_log.previous.txt")
            try:
                data = previous.read_bytes()
                if data and not data.endswith(b"\n"):
                    data += b"\n"
            except OSError:
                pass
        elif st.st_ino != self._inode:
            # Steam switched to a new file: finish the old one first.
            data = self._file.read()
            self._file.close()
            self._file = None
            if (self._buffer + data) and not (self._buffer + data).endswith(b"\n"):
                data += b"\n"  # end the old file's last, unfinished line
        elif st.st_size < self._file.tell():
            # Truncated in place: start over, keep the state.
            self._file.close()
            self._file = None
            self._buffer = b""
        if self._file is None:
            self._file = self._path.open("rb")
            self._inode = st.st_ino
        data += self._file.read()
        if not data:
            return []
        *lines, self._buffer = (self._buffer + data).split(b"\n")
        return [raw.decode("utf-8", errors="replace") for raw in lines]

    def close(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None
