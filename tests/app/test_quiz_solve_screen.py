"""AppTest tests for the quiz solving and result screen (#12)."""

from datetime import datetime, timezone
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from itm_arena.db.models import Quiz
from itm_arena.db.session import (
    create_session_factory,
    create_sqlite_engine,
    create_tables,
    session_scope,
)
from itm_arena.domain.types import QuestionDraft, QuizDraft, SubmittedAnswer
from itm_arena.services.auth import enter
from itm_arena.services.quizzes import create_quiz, start_attempt, submit_attempt
from itm_arena.ui import navigation
from itm_arena.ui.navigation import Screen
from itm_arena.ui.screens import quiz_solve, ranking
from itm_arena.ui.resources import DATABASE_URL_ENV
from itm_arena.ui.selection import open_quiz

APP_PATH = str(Path(__file__).resolve().parents[2] / "app.py")
NOW = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)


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
    owner_id = add_user(factory, "Mina")
    draft = QuizDraft(
        questions=[
            QuestionDraft(text=f"Q{i + 1}", choices=["a", "b", "c", "d"], answer_index=i % 4)
            for i in range(10)
        ]
    )
    return create_quiz(factory, owner_id, "Mina", draft)


def add_user(factory, nickname):
    return enter(factory, nickname, "1234", NOW).user_id


def log_in_as(nickname):
    at = AppTest.from_file(APP_PATH, default_timeout=10)
    at.run()
    at.text_input(key="entry_nickname").input(nickname)
    at.text_input(key="entry_pin").input("1234")
    at.button(key="entry_submit").click()
    at.run()
    return at


def open_solve(at, monkeypatch, quiz_id):
    # Stands in for the quiz list (#10): one button that opens Solve for the quiz
    def launcher(factory, user):
        if st.button("Open", key="test_open"):
            open_quiz(quiz_id, "solve")

    monkeypatch.setattr(
        navigation,
        "SCREENS",
        [
            Screen("quizzes", "Quizzes", launcher),
            Screen("solve", "Solve", quiz_solve.render, hidden=True),
            Screen("ranking", "Ranking", ranking.render, hidden=True),
        ],
    )
    at.run()
    at.button(key="test_open").click().run()
    return at


def radios(at, quiz_id):
    return [radio for radio in at.radio if radio.key.startswith(f"solve_{quiz_id}_")]


def answer(at, quiz_id, picks):
    # picks[i] is the choice index for the question at position i + 1
    for radio, pick in zip(radios(at, quiz_id), picks):
        radio.set_value(pick)
    at.run()


SIX_RIGHT = [(p - 1) % 4 if p <= 6 else p % 4 for p in range(1, 11)]


def test_no_selected_quiz_shows_a_message(factory, monkeypatch):
    add_user(factory, "jun")
    at = log_in_as("jun")
    monkeypatch.setattr(navigation, "SCREENS", [Screen("solve", "Solve", quiz_solve.render)])
    at.run()

    assert not at.exception
    assert [info.value for info in at.info] == [
        "Choose a quiz on the Quizzes page in the sidebar first."
    ]


def test_questions_start_empty_and_submit_waits_for_every_answer(factory, quiz, monkeypatch):
    add_user(factory, "jun")
    at = open_solve(log_in_as("jun"), monkeypatch, quiz)

    assert not at.exception
    assert [radio.label for radio in radios(at, quiz)] == [f"{p}. Q{p}" for p in range(1, 11)]
    assert all(radio.value is None for radio in radios(at, quiz))
    assert at.button(key=f"solve_submit_{quiz}").disabled

    answer(at, quiz, SIX_RIGHT[:9])
    assert at.button(key=f"solve_submit_{quiz}").disabled

    answer(at, quiz, SIX_RIGHT)
    assert not at.button(key=f"solve_submit_{quiz}").disabled


def test_submitting_shows_the_score_and_the_correct_answers(factory, quiz, monkeypatch):
    add_user(factory, "jun")
    at = open_solve(log_in_as("jun"), monkeypatch, quiz)
    answer(at, quiz, SIX_RIGHT)

    at.button(key=f"solve_submit_{quiz}").click().run()

    assert not at.exception
    assert [header.value for header in at.subheader] == ["Your score: 6 / 10"]
    lines = [text.value for text in at.markdown if "Your answer" in text.value]
    assert lines[0] == "Correct · Your answer: a · Correct answer: a"
    # Question 7: the correct answer is (7 - 1) % 4 = 2 (c), and the pick is 7 % 4 = 3 (d)
    assert lines[6] == "Wrong · Your answer: d · Correct answer: c"
    assert not radios(at, quiz)


def test_an_already_solved_quiz_shows_its_result(factory, quiz, monkeypatch):
    jun = add_user(factory, "jun")
    views = start_attempt(factory, quiz, jun)
    submit_attempt(
        factory,
        quiz,
        jun,
        [SubmittedAnswer(view.question_id, SIX_RIGHT[view.position - 1]) for view in views],
    )

    at = open_solve(log_in_as("jun"), monkeypatch, quiz)

    assert not at.exception
    assert [header.value for header in at.subheader] == ["Your score: 6 / 10"]
    assert not radios(at, quiz)


def test_own_quiz_shows_the_service_message(factory, quiz, monkeypatch):
    at = open_solve(log_in_as("Mina"), monkeypatch, quiz)

    assert not at.exception
    assert [warning.value for warning in at.warning] == ["You cannot solve your own quiz."]
    assert not radios(at, quiz)


def test_hidden_quiz_shows_the_service_message(factory, quiz, monkeypatch):
    add_user(factory, "jun")
    with session_scope(factory) as session:
        session.get(Quiz, quiz).hidden_by_reports = True

    at = open_solve(log_in_as("jun"), monkeypatch, quiz)

    assert not at.exception
    assert [warning.value for warning in at.warning] == ["This quiz is not available."]


def test_the_result_links_to_the_ranking(factory, quiz, monkeypatch):
    add_user(factory, "jun")
    at = open_solve(log_in_as("jun"), monkeypatch, quiz)
    answer(at, quiz, SIX_RIGHT)
    at.button(key=f"solve_submit_{quiz}").click().run()

    at.button(key=f"solve_ranking_{quiz}").click().run()

    assert not at.exception
    assert [header.value for header in at.header] == ["Ranking"]
