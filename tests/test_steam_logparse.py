# All app ids, paths and timestamps below are made up.
from rpc_buddy.modules.steam.logparse import (
    MAX_RUNNING,
    STEAM_STARTED,
    GameTracker,
    LogFollower,
    parse_line,
)

ADDED = (
    '[2026-01-01 12:00:00] Game process added : AppID 1000001 "/home/u/.local/share/'
    'Steam/steamrt64/steam-launch-wrapper -- reaper SteamLaunch AppId=1000001 --"'
)
UPDATED = '[2026-01-01 12:00:05] Game process updated : AppID 1000001 "…"'
REMOVED = '[2026-01-01 13:15:00] Game process removed: AppID 1000001 "…"'
STARTED = "[2026-01-01 14:00:00] Client version: 1000000001"
NOW = parse_line('[2026-01-01 14:00:00] Game process added : AppID 1 ""').timestamp


def test_parse_added_updated_removed():
    assert parse_line(ADDED).kind == "added"
    assert parse_line(ADDED).appid == "1000001"
    assert parse_line(UPDATED).kind == "updated"
    assert parse_line(REMOVED).kind == "removed"


def test_parse_ignores_other_lines():
    assert parse_line("[2026-01-01 12:00:05] ThreadGetProcessExitCode: no such process") is None
    assert parse_line("[2026-01-01 12:00:00] AppID 1000001 adding PID 4242 as a tracked") is None
    assert parse_line("") is None
    assert parse_line("[2026-01-01 12:00:00] Client version: unknown") is None


def test_parse_steam_start():
    event = parse_line(STARTED)
    assert event.kind == STEAM_STARTED
    assert event.appid == ""


def test_tracker_start_time_is_first_added():
    t = GameTracker()
    t.feed(parse_line(ADDED))
    t.feed(parse_line(UPDATED))
    game = t.current(NOW)
    assert game.appid == "1000001"
    assert game.started == parse_line(ADDED).timestamp


def test_tracker_removed_clears():
    t = GameTracker()
    for line in (ADDED, UPDATED, REMOVED):
        t.feed(parse_line(line))
    assert t.current(NOW) is None


def test_tracker_most_recent_game_wins():
    t = GameTracker()
    t.feed(parse_line(ADDED))
    t.feed(parse_line('[2026-01-01 12:30:00] Game process added : AppID 1000002 "…"'))
    assert t.current(NOW).appid == "1000002"
    t.feed(parse_line('[2026-01-01 12:45:00] Game process removed: AppID 1000002 "…"'))
    assert t.current(NOW).appid == "1000001"


def test_tracker_ignores_games_running_too_long():
    t = GameTracker()
    t.feed(parse_line(ADDED))  # Steam crashed before logging "removed"
    started = parse_line(ADDED).timestamp
    assert t.current(started + MAX_RUNNING).appid == "1000001"
    assert t.current(started + MAX_RUNNING + 1) is None


def test_tracker_stale_game_does_not_hide_newer_one():
    t = GameTracker()
    t.feed(parse_line(ADDED))
    t.feed(parse_line('[2026-01-01 23:00:00] Game process added : AppID 1000002 "…"'))
    t.feed(parse_line('[2026-01-01 23:30:00] Game process removed: AppID 1000002 "…"'))
    t.feed(parse_line('[2026-01-02 01:00:00] Game process added : AppID 1000003 "…"'))
    assert t.current(parse_line(ADDED).timestamp + MAX_RUNNING + 3600).appid == "1000003"


def test_tracker_steam_start_clears_games_left_by_a_crash():
    t = GameTracker()
    t.feed(parse_line(ADDED))  # the PC crashed, no "removed" line
    t.feed(parse_line(STARTED))
    assert t.current(NOW) is None
    t.feed(parse_line('[2026-01-01 14:05:00] Game process added : AppID 1000001 "…"'))
    assert t.current(NOW).started == parse_line(STARTED).timestamp + 300


def test_follower_replays_previous_file_first(tmp_path):
    (tmp_path / "console_log.previous.txt").write_text(ADDED)  # no final newline
    log = tmp_path / "console_log.txt"
    log.write_text(UPDATED + "\n" + "[2026-01-01 12:00:06] partial")
    f = LogFollower(log)
    assert f.poll() == [ADDED, UPDATED]
    assert f.poll() == []
    with log.open("a") as out:
        out.write(" line\n")
    assert f.poll() == ["[2026-01-01 12:00:06] partial line"]
    f.close()


def test_follower_keeps_reading_when_steam_switches_files(tmp_path):
    log = tmp_path / "console_log.txt"
    log.write_text(ADDED + "\n")
    f = LogFollower(log)
    assert f.poll() == [ADDED]
    with log.open("a") as out:
        out.write(UPDATED + "\n")  # written just before the switch, not read yet
    log.rename(tmp_path / "console_log.previous.txt")
    log.write_text(REMOVED + "\n")
    assert f.poll() == [UPDATED, REMOVED]
    log.unlink()
    assert f.poll() is None
    f.close()
