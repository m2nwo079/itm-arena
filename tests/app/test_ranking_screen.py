"""AppTest tests for the ranking screen (#13)."""

from datetime import datetime, timezone
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from itm_arena.db.session import create_session_factory, create_sqlite_engine, create_tables
from itm_arena.domain.types import QuestionDraft, QuizDraft, SubmittedAnswer
from itm_arena.services.auth import enter
from itm_arena.services.moderation import report_quiz, set_hidden_by_owner
from itm_arena.services.quizzes import create_quiz, start_attempt, submit_attempt
from itm_arena.ui import navigation
from itm_arena.ui.navigation import Screen
from itm_arena.ui.resources import DATABASE_URL_ENV
from itm_arena.ui.screens import ranking
from itm_arena.ui.selection import open_quiz

APP_PATH = str(Path(__file__).resolve().parents[2] / "app.py")
NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
OWNER = "Mina"


@pytest.fixture
def factory(tmp_path, monkeypatch):
    # The test and the app share one temporary database file
    url = f"sqlite+pysqlite:///{tmp_path / 'test.db'}"
    monkeypatch.setenv(DATABASE_URL_ENV, url)
    engine = create_sqlite_engine(url)
    create_tables(engine)
    return create_session_factory(engine)


@pytest.fixture
def quiz(factory):
    # Mina's quiz: the question at position p has its correct answer at (p - 1) % 4
    owner_id = add_user(factory, OWNER)
    draft = QuizDraft(
        questions=[
            QuestionDraft(text=f"Q{i + 1}", choices=["a", "b", "c", "d"], answer_index=i % 4)
            for i in range(10)
        ]
    )
    return create_quiz(factory, owner_id, OWNER, draft)


def add_user(factory, nickname):
    # Creates the account, or logs in and returns the same id if it exists already
    return enter(factory, nickname, "1234", NOW).user_id


def log_in_as(nickname):
    at = AppTest.from_file(APP_PATH, default_timeout=10)
    at.run()
    at.text_input(key="entry_nickname").input(nickname)
    at.text_input(key="entry_pin").input("1234")
    at.button(key="entry_submit").click()
    at.run()
    return at


def solve(factory, quiz_id, nickname, score):
    # Answers the first `score` questions correctly and the rest wrongly
    solver_id = add_user(factory, nickname)
    answers = []
    for view in start_attempt(factory, quiz_id, solver_id):
        correct = (view.position - 1) % 4
        picked = correct if view.position <= score else (correct + 1) % 4
        answers.append(SubmittedAnswer(question_id=view.question_id, selected_index=picked))
    submit_attempt(factory, quiz_id, solver_id, answers)
    return solver_id


def open_ranking(at, monkeypatch, quiz_id):
    # Stands in for the quiz list (#10): one button that opens Ranking for the quiz
    def launcher(factory, user):
        if st.button("Open", key="test_open"):
            open_quiz(quiz_id, "ranking")

    monkeypatch.setattr(
        navigation,
        "SCREENS",
        [
            Screen("quizzes", "Quizzes", launcher),
            Screen("ranking", "Ranking", ranking.render, hidden=True),
        ],
    )
    at.run()
    at.button(key="test_open").click().run()
    return at


def visitor(factory):
    # Nobody who solved the quiz: anyone may read a ranking
    add_user(factory, "jun")
    return log_in_as("jun")


def test_tied_scores_share_a_rank(factory, quiz, monkeypatch):
    # Saved out of order, so the table has to sort instead of echoing the input
    solve(factory, quiz, "cal", 10)
    solve(factory, quiz, "amy", 10)
    solve(factory, quiz, "ben", 8)
    at = open_ranking(visitor(factory), monkeypatch, quiz)

    assert not at.exception
    table = at.dataframe[0].value
    assert list(table["Rank"]) == [1, 1, 3]
    assert list(table["Nickname"]) == ["amy", "cal", "ben"]
    assert list(table["Score"]) == [10, 10, 8]


def test_hidden_by_owner_shows_the_service_message(factory, quiz, monkeypatch):
    solve(factory, quiz, "amy", 10)
    set_hidden_by_owner(factory, quiz, add_user(factory, OWNER), True)
    at = open_ranking(visitor(factory), monkeypatch, quiz)

    assert not at.exception
    assert [warning.value for warning in at.warning] == ["This quiz is not available."]
    assert len(at.dataframe) == 0


def test_hidden_by_reports_shows_the_service_message(factory, quiz, monkeypatch):
    solve(factory, quiz, "amy", 10)
    for name in ("ben", "cal", "dan"):
        report_quiz(factory, quiz, add_user(factory, name))
    at = open_ranking(visitor(factory), monkeypatch, quiz)

    assert not at.exception
    assert [warning.value for warning in at.warning] == ["This quiz is not available."]
    assert len(at.dataframe) == 0


def test_quiz_without_attempts_shows_a_line(factory, quiz, monkeypatch):
    at = open_ranking(visitor(factory), monkeypatch, quiz)

    assert not at.exception
    assert [info.value for info in at.info] == ["Nobody has solved this quiz yet."]
    assert len(at.dataframe) == 0


def test_no_selected_quiz_shows_a_message(factory, monkeypatch):
    at = visitor(factory)
    monkeypatch.setattr(navigation, "SCREENS", [Screen("ranking", "Ranking", ranking.render)])
    at.run()

    assert not at.exception
    assert [info.value for info in at.info] == [
        "Choose a quiz on the Quizzes page in the sidebar first."
    ]


def test_ranking_shows_only_nicknames_and_scores(factory, quiz, monkeypatch):
    solve(factory, quiz, "amy", 7)
    at = open_ranking(visitor(factory), monkeypatch, quiz)

    assert list(at.dataframe[0].value.columns) == ["Rank", "Nickname", "Score"]
    # Nothing else is written on the screen, so no question or answer can leak into it
        # The question text never reaches this screen, so no answer can be read off it
    assert "Q1" not in " ".join(markdown.value for markdown in at.markdown)


def test_hidden_then_shown_again_keeps_the_ranking(factory, quiz, monkeypatch):
    solve(factory, quiz, "amy", 9)
    owner_id = add_user(factory, OWNER)
    set_hidden_by_owner(factory, quiz, owner_id, True)
    set_hidden_by_owner(factory, quiz, owner_id, False)
    at = open_ranking(visitor(factory), monkeypatch, quiz)

    assert not at.exception
    table = at.dataframe[0].value
    assert list(table["Nickname"]) == ["amy"]
    assert list(table["Score"]) == [9]


def test_owner_sees_the_ranking_of_their_own_quiz(factory, quiz, monkeypatch):
    # The owner cannot solve their own quiz, but reading its ranking is allowed
    solve(factory, quiz, "amy", 5)
    at = open_ranking(log_in_as(OWNER), monkeypatch, quiz)

    assert not at.exception
    assert list(at.dataframe[0].value["Nickname"]) == ["amy"]