from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from itm_arena.ui import navigation
from itm_arena.ui.navigation import SCREENS, Screen
from itm_arena.ui.resources import DATABASE_URL_ENV
from itm_arena.ui.selection import open_quiz, selected_quiz_id

APP_PATH = str(Path(__file__).resolve().parents[2] / "app.py")


@pytest.fixture
def logged_in_app(tmp_path, monkeypatch):
    monkeypatch.setenv(DATABASE_URL_ENV, f"sqlite+pysqlite:///{tmp_path / 'test.db'}")
    at = AppTest.from_file(APP_PATH, default_timeout=10)
    at.run()
    at.text_input(key="entry_nickname").input("Minwoo")
    at.text_input(key="entry_pin").input("1234")
    at.button(key="entry_submit").click()
    at.run()
    return at


def test_screen_paths_are_unique():
    paths = [screen.url_path for screen in SCREENS]

    assert len(paths) == len(set(paths))


def test_sidebar_lists_only_built_screens():
    # Every visible screen is built; the hidden ones need a selected quiz
    visible = [screen.title for screen in SCREENS if not screen.hidden]

    assert visible == ["Quizzes", "Make my quiz", "My quiz"]


def test_quiz_list_is_shown_after_login(logged_in_app):
    assert not logged_in_app.exception
    assert [header.value for header in logged_in_app.header] == ["Quizzes"]


def test_open_quiz_switches_screen_and_keeps_the_selection(logged_in_app, monkeypatch):
    def list_with_button(factory, user):
        if st.button("Open quiz 7", key="open_7"):
            open_quiz(7, "solve")

    def solve_showing_selection(factory, user):
        st.write(f"Selected quiz: {selected_quiz_id()}")

    monkeypatch.setattr(
        navigation,
        "SCREENS",
        [
            Screen("quizzes", "Quizzes", list_with_button),
            Screen("solve", "Solve", solve_showing_selection, hidden=True),
        ],
    )
    logged_in_app.run()

    logged_in_app.button(key="open_7").click().run()

    assert not logged_in_app.exception
    assert "Selected quiz: 7" in [text.value for text in logged_in_app.markdown]