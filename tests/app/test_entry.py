from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from itm_arena.ui.entry import remaining_minutes
from itm_arena.ui.resources import DATABASE_URL_ENV

APP_PATH = str(Path(__file__).resolve().parents[2] / "app.py")


@pytest.fixture
def app(tmp_path, monkeypatch):
    # A new database file per test keeps the tests independent
    monkeypatch.setenv(DATABASE_URL_ENV, f"sqlite+pysqlite:///{tmp_path / 'test.db'}")
    at = AppTest.from_file(APP_PATH, default_timeout=10)
    at.run()
    return at


def submit(at, nickname, pin):
    at.text_input(key="entry_nickname").input(nickname)
    at.text_input(key="entry_pin").input(pin)
    at.button(key="entry_submit").click()
    at.run()


def sidebar_text(at):
    return " ".join(element.value for element in at.sidebar.markdown)


def test_entry_screen_is_shown_first(app):
    assert not app.exception
    assert app.text_input(key="entry_nickname") is not None
    assert "user_id" not in app.session_state


def test_invalid_nickname_shows_format_error(app):
    submit(app, "a", "1234")

    assert [error.value for error in app.error] == [
        "Nickname must be 2 to 12 Korean letters, English letters, or digits."
    ]
    assert "user_id" not in app.session_state


def test_invalid_pin_shows_format_error(app):
    submit(app, "Minwoo", "12a")

    assert [error.value for error in app.error] == ["PIN must be exactly 4 digits."]


def test_new_nickname_logs_in_and_shows_sidebar(app):
    submit(app, "Minwoo", "1234")

    assert not app.exception
    assert app.session_state["nickname"] == "Minwoo"
    assert "Minwoo" in sidebar_text(app)


def test_existing_nickname_with_correct_pin_logs_in(app):
    submit(app, "Minwoo", "1234")
    app.sidebar.button(key="logout").click().run()

    submit(app, "minwoo", "1234")

    assert app.session_state["nickname"] == "Minwoo"


def test_wrong_pin_shows_error(app):
    submit(app, "Minwoo", "1234")
    app.sidebar.button(key="logout").click().run()

    submit(app, "Minwoo", "9999")

    assert [error.value for error in app.error] == [
        "Incorrect PIN. If this is your first visit, "
        "this nickname is already taken; please choose another one."
    ]
    assert "user_id" not in app.session_state


def test_fifth_wrong_pin_shows_lock_message(app):
    submit(app, "Minwoo", "1234")
    app.sidebar.button(key="logout").click().run()

    for _ in range(5):
        submit(app, "Minwoo", "9999")

    assert [error.value for error in app.error] == [
        "Too many failed attempts. Try again in 10 minute(s)."
    ]


def test_spaces_around_the_nickname_are_ignored(app):
    submit(app, " Minwoo ", "1234")
    assert app.session_state["nickname"] == "Minwoo"
    app.sidebar.button(key="logout").click().run()

    submit(app, "Minwoo  ", "1234")

    assert app.session_state["nickname"] == "Minwoo"
    

def test_logout_returns_to_entry_screen(app):
    submit(app, "Minwoo", "1234")

    app.sidebar.button(key="logout").click().run()

    assert "user_id" not in app.session_state
    assert app.text_input(key="entry_nickname") is not None


@pytest.mark.parametrize(
    ("remaining", "expected"),
    [
        (timedelta(minutes=10), 10),
        (timedelta(minutes=9, seconds=1), 10),
        (timedelta(seconds=30), 1),
        (timedelta(seconds=0), 1),
    ],
)
def test_remaining_minutes_rounds_up(remaining, expected):
    now = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)

    assert remaining_minutes(now + remaining, now) == expected