from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select
from streamlit.testing.v1 import AppTest

from itm_arena.db.models import Question, Quiz
from itm_arena.db.session import (
    create_session_factory,
    create_sqlite_engine,
    create_tables,
)
from itm_arena.services.auth import enter
from itm_arena.ui.resources import DATABASE_URL_ENV
from itm_arena.ui.screens.quiz_create import (
    PRIVACY_NOTICE,
    answer_key,
    choice_key,
    text_key,
)


def screen_script():
    # Runs inside AppTest, so it imports what it needs itself
    import streamlit as st

    from itm_arena.ui.resources import database_url, get_session_factory
    from itm_arena.ui.screens import quiz_create

    factory = get_session_factory(database_url())
    quiz_create.render(factory, st.session_state["test_user"])


@pytest.fixture
def factory(tmp_path, monkeypatch):
    url = f"sqlite+pysqlite:///{tmp_path / 'test.db'}"
    monkeypatch.setenv(DATABASE_URL_ENV, url)
    engine = create_sqlite_engine(url)
    create_tables(engine)
    return create_session_factory(engine)


@pytest.fixture
def app(factory):
    from itm_arena.ui.current_user import CurrentUser

    result = enter(factory, "Mina", "1234", datetime.now(UTC))
    at = AppTest.from_function(screen_script, default_timeout=10)
    at.session_state["test_user"] = CurrentUser(result.user_id, result.nickname)
    at.run()
    return at


def fill_valid_quiz(at):
    for question in range(1, 11):
        at.text_input(key=text_key(question)).input(f"  Question {question}?  ")
        for choice in range(1, 5):
            at.text_input(key=choice_key(question, choice)).input(f"Answer {choice}")
        at.radio(key=answer_key(question)).set_value(1)
    at.run()


def count(factory, model):
    with factory() as session:
        return session.scalar(select(func.count()).select_from(model))


def error_texts(at):
    return [error.value for error in at.error]


def test_privacy_notice_is_shown_above_the_form(app):
    assert not app.exception
    assert PRIVACY_NOTICE in [info.value for info in app.info]


def test_empty_form_shows_errors_with_question_numbers_and_saves_nothing(app, factory):
    app.button(key="quiz_create_review").click().run()

    errors = error_texts(app)
    assert "Question 1: Question is empty" in errors
    assert "Question 10: Choose the correct answer." in errors
    assert count(factory, Quiz) == 0


def test_valid_quiz_is_reviewed_and_saved_with_cleaned_text(app, factory):
    fill_valid_quiz(app)
    app.button(key="quiz_create_review").click().run()

    assert not app.error
    shown = [text.value for text in app.markdown]
    assert "Question 3?" in shown
    assert "2. Answer 2 (correct answer)" in shown

    app.button(key="quiz_create_confirm").click().run()

    assert "Your quiz has been saved." in [s.value for s in app.success]
    assert count(factory, Quiz) == 1
    assert count(factory, Question) == 10
    with factory() as session:
        quiz = session.scalar(select(Quiz))
        assert quiz.title == "Mina's quiz"
        first = session.scalar(select(Question).order_by(Question.position))
        # Spaces around the text are removed before saving
        assert first.text == "Question 1?"


def test_back_to_edit_keeps_what_was_typed(app):
    fill_valid_quiz(app)
    app.button(key="quiz_create_review").click().run()

    app.button(key="quiz_create_back").click().run()

    assert app.text_input(key=text_key(4)).value == "Question 4?"
    assert app.text_input(key=choice_key(4, 3)).value == "Answer 3"
    assert app.radio(key=answer_key(4)).value == 1


def test_user_who_already_has_a_quiz_sees_a_message_instead_of_the_form(app):
    fill_valid_quiz(app)
    app.button(key="quiz_create_review").click().run()
    app.button(key="quiz_create_confirm").click().run()

    app.run()

    assert "You already have a quiz. Each user can make one quiz." in [i.value for i in app.info]
    assert PRIVACY_NOTICE not in [i.value for i in app.info]
    assert not app.text_input
