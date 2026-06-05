from datetime import datetime, timedelta

from app.handlers.reminders import parse_reminder_request


def test_parse_duration_reminder_minutes():
    now = datetime(2026, 6, 5, 10, 0)
    run_time, text, error = parse_reminder_request("in 30 minutes to stretch", now=now)

    assert error == ""
    assert run_time == now + timedelta(minutes=30)
    assert text == "stretch"


def test_parse_tomorrow_at_reminder():
    now = datetime(2026, 6, 5, 18, 15)
    run_time, text, error = parse_reminder_request("tomorrow at 09:00 to call Ali", now=now)

    assert error == ""
    assert run_time == datetime(2026, 6, 6, 9, 0)
    assert text == "call Ali"


def test_parse_at_time_rolls_to_tomorrow_if_passed_today():
    now = datetime(2026, 6, 5, 22, 0)
    run_time, text, error = parse_reminder_request("at 21:00 to review notes", now=now)

    assert error == ""
    assert run_time == datetime(2026, 6, 6, 21, 0)
    assert text == "review notes"


def test_parse_iso_like_reminder():
    now = datetime(2026, 6, 5, 10, 0)
    run_time, text, error = parse_reminder_request("2026-06-10 14:30 to send report", now=now)

    assert error == ""
    assert run_time == datetime(2026, 6, 10, 14, 30)
    assert text == "send report"


def test_reject_past_today_reminder():
    now = datetime(2026, 6, 5, 18, 15)
    run_time, text, error = parse_reminder_request("today at 09:00 to call Ali", now=now)

    assert run_time is None
    assert text == ""
    assert "already passed" in error

