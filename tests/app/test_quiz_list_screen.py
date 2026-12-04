from datetime import datetime, timezone
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from itm_arena.db.models import Attempt, Quiz
from itm_arena.db.repository import QuizRepository
from itm_arena.db.session import (
    create_session_factory,
    create_sqlite_engine,
    create_tables,
    session_scope,
)
from itm_arena.domain.types import QuestionDraft, QuizDraft
from itm_arena.services.auth import enter
from itm_arena.services.moderation import report_quiz
from itm_arena.ui.resources import DATABASE_URL_ENV
from itm_arena.ui.selection import SELECTED_QUIZ_KEY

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


def add_user(factory, nickname):
    return enter(factory, nickname, "1234", NOW).user_id


def add_quiz(factory, owner_id, title):
    question = QuestionDraft(text="Q", choices=["a", "b", "c", "d"], answer_index=0)
    with session_scope(factory) as session:
        quiz = QuizRepository(session).create_with_questions(
            owner_id=owner_id, title=title, draft=QuizDraft(questions=[question] * 10)
        )
        return quiz.id


def log_in_as(nickname):
    at = AppTest.from_file(APP_PATH, default_timeout=10)
    at.run()
    at.text_input(key="entry_nickname").input(nickname)
    at.text_input(key="entry_pin").input("1234")
    at.button(key="entry_submit").click()
    at.run()
    return at


def report_count(factory, quiz_id):
    with factory() as session:
        return session.get(Quiz, quiz_id).report_count


def button_keys(at):
    return {button.key for button in at.button}


def test_empty_list_shows_a_message(factory):
    add_user(factory, "Minwoo")

    at = log_in_as("Minwoo")

    assert not at.exception
    assert [info.value for info in at.info] == [
        "No quizzes yet. Be the first to make one in Make my quiz."
    ]


def test_own_and_solved_quizzes_have_no_solve_button(factory):
    minwoo = add_user(factory, "Minwoo")
    byunghwa = add_user(factory, "Byunghwa")
    mingyu = add_user(factory, "Mingyu")
    own = add_quiz(factory, minwoo, "Quiz about Minwoo")
    solved = add_quiz(factory, byunghwa, "Quiz about Byunghwa")
    fresh = add_quiz(factory, mingyu, "Quiz about Mingyu")
    with session_scope(factory) as session:
        session.add(Attempt(quiz_id=solved, solver_id=minwoo, score=5))

    at = log_in_as("Minwoo")

    assert not at.exception
    assert [text.value for text in at.markdown if text.value.startswith("**")] == [
        "**Quiz about Mingyu**",
        "**Quiz about Byunghwa**",
        "**Quiz about Minwoo**",
    ]
    assert [caption.value for caption in at.caption] == ["Solved", "Your quiz"]
    keys = button_keys(at)
    assert f"quiz_list_solve_{fresh}" in keys
    assert f"quiz_list_solve_{solved}" not in keys
    assert f"quiz_list_solve_{own}" not in keys
    assert {f"quiz_list_ranking_{quiz}" for quiz in (own, solved, fresh)} <= keys


@pytest.mark.parametrize(("button", "header"), [("solve", "Solve"), ("ranking", "Ranking")])
def test_buttons_open_the_screen_for_that_quiz(factory, button, header):
    add_user(factory, "Minwoo")
    byunghwa = add_user(factory, "Byunghwa")
    quiz = add_quiz(factory, byunghwa, "Quiz about Byunghwa")
    at = log_in_as("Minwoo")

    at.button(key=f"quiz_list_{button}_{quiz}").click().run()

    assert not at.exception
    assert at.session_state[SELECTED_QUIZ_KEY] == quiz
    assert [item.value for item in at.header] == [header]


def test_own_quiz_has_no_report_button(factory):
    minwoo = add_user(factory, "Minwoo")
    own = add_quiz(factory, minwoo, "Quiz about Minwoo")

    at = log_in_as("Minwoo")

    assert f"quiz_list_report_{own}" not in button_keys(at)


def test_report_needs_confirmation_and_then_marks_the_quiz(factory):
    add_user(factory, "Minwoo")
    byunghwa = add_user(factory, "Byunghwa")
    quiz = add_quiz(factory, byunghwa, "Quiz about Byunghwa")
    at = log_in_as("Minwoo")

    at.button(key=f"quiz_list_report_{quiz}").click().run()

    assert len(at.warning) == 1
    assert report_count(factory, quiz) == 0

    at.button(key=f"quiz_list_confirm_{quiz}").click().run()

    assert not at.exception
    assert [item.value for item in at.success] == ["Thank you. The quiz has been reported."]
    assert report_count(factory, quiz) == 1
    assert "Reported" in [caption.value for caption in at.caption]
    assert f"quiz_list_report_{quiz}" not in button_keys(at)


def test_cancel_does_not_report(factory):
    add_user(factory, "Minwoo")
    byunghwa = add_user(factory, "Byunghwa")
    quiz = add_quiz(factory, byunghwa, "Quiz about Byunghwa")
    at = log_in_as("Minwoo")

    at.button(key=f"quiz_list_report_{quiz}").click().run()
    at.button(key=f"quiz_list_cancel_{quiz}").click().run()

    assert report_count(factory, quiz) == 0
    assert len(at.warning) == 0
    assert f"quiz_list_report_{quiz}" in button_keys(at)


def test_third_report_hides_the_quiz_from_the_list(factory):
    byunghwa = add_user(factory, "Byunghwa")
    quiz = add_quiz(factory, byunghwa, "Quiz about Byunghwa")
    for name in ["Mingyu", "Seokhyun"]:
        report_quiz(factory, quiz, add_user(factory, name))
    add_user(factory, "Minwoo")
    at = log_in_as("Minwoo")

    at.button(key=f"quiz_list_report_{quiz}").click().run()
    at.button(key=f"quiz_list_confirm_{quiz}").click().run()

    assert not at.exception
    assert [info.value for info in at.info] == [
        "No quizzes yet. Be the first to make one in Make my quiz."
    ]
