"""AppTest tests for the my quiz screen (#47)."""

from datetime import datetime, timezone

import pytest
from streamlit.testing.v1 import AppTest

from itm_arena.db.session import (
    create_session_factory,
    create_sqlite_engine,
    create_tables,
)
from itm_arena.domain.types import QuestionDraft, QuizDraft, SubmittedAnswer
from itm_arena.domain.validation import CHOICE_COUNT
from itm_arena.services.auth import enter
from itm_arena.services.moderation import (
    list_visible_quizzes,
    report_quiz,
    set_hidden_by_owner,
)
from itm_arena.services.quizzes import (
    create_quiz,
    quiz_title,
    start_attempt,
    submit_attempt,
)
from itm_arena.services.ranking import my_quiz, quiz_ranking
from itm_arena.ui.current_user import CurrentUser
from itm_arena.ui.resources import DATABASE_URL_ENV

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
OWNER = "Byunghwa"
SOLVER = "Minwoo"


def screen_script():
    # Runs inside AppTest, so it imports what it needs itself
    import streamlit as st

    from itm_arena.ui.resources import database_url, get_session_factory
    from itm_arena.ui.screens import my_quiz as screen

    factory = get_session_factory(database_url())
    screen.render(factory, st.session_state["test_user"])


@pytest.fixture
def factory(tmp_path, monkeypatch):
    # The test and the screen share one temporary database file
    url = f"sqlite+pysqlite:///{tmp_path / 'test.db'}"
    monkeypatch.setenv(DATABASE_URL_ENV, url)
    engine = create_sqlite_engine(url)
    create_tables(engine)
    return create_session_factory(engine)


def add_user(factory, nickname):
    return enter(factory, nickname, "1234", NOW).user_id


def add_quiz(factory, owner_id):
    # The question at position p has its correct answer at (p - 1) % CHOICE_COUNT
    draft = QuizDraft(
        questions=[
            QuestionDraft(
                text=f"Q{number + 1}",
                choices=["a", "b", "c", "d"],
                answer_index=number % CHOICE_COUNT,
            )
            for number in range(10)
        ]
    )
    return create_quiz(factory, owner_id, OWNER, draft)


def solve(factory, quiz_id, solver_id, score):
    # The first `score` questions right and the rest wrong
    answers = []
    for view in start_attempt(factory, quiz_id, solver_id):
        correct = (view.position - 1) % CHOICE_COUNT
        picked = correct if view.position <= score else (correct + 1) % CHOICE_COUNT
        answers.append(
            SubmittedAnswer(question_id=view.question_id, selected_index=picked)
        )
    submit_attempt(factory, quiz_id, solver_id, answers)


def open_screen(owner_id):
    at = AppTest.from_function(screen_script, default_timeout=10)
    at.session_state["test_user"] = CurrentUser(owner_id, OWNER)
    at.run()
    return at


def button_keys(at):
    return {button.key for button in at.button}


def hide_by_reports(factory, quiz_id):
    for number in range(3):
        report_quiz(factory, quiz_id, add_user(factory, f"Reporter{number}"))


def test_a_user_without_a_quiz_is_pointed_at_the_make_screen(factory):
    at = open_screen(add_user(factory, OWNER))

    assert not at.exception
    assert [info.value for info in at.info] == [
        "You have not made a quiz yet. Make one in Make my quiz."
    ]
    assert button_keys(at) == set()


def test_the_title_and_the_counts_are_shown(factory):
    owner = add_user(factory, OWNER)
    quiz_id = add_quiz(factory, owner)
    solve(factory, quiz_id, add_user(factory, SOLVER), 7)

    at = open_screen(owner)

    assert not at.exception
    assert f"**{quiz_title(OWNER)}**" in [item.value for item in at.markdown]
    assert [caption.value for caption in at.caption] == ["Attempts 1 · Reports 0"]
    assert [item.value for item in at.success] == ["This quiz is in the quiz list."]


def test_hiding_takes_the_quiz_out_of_the_list(factory):
    owner = add_user(factory, OWNER)
    add_quiz(factory, owner)

    at = open_screen(owner)
    at.button(key="my_quiz_hide").click().run()

    assert not at.exception
    assert my_quiz(factory, owner).hidden_by_owner is True
    assert list_visible_quizzes(factory) == []
    assert [warning.value for warning in at.warning] == [
        "You have hidden this quiz, so it is not in the quiz list."
    ]
    assert button_keys(at) == {"my_quiz_show"}


def test_showing_it_again_brings_back_the_same_ranking(factory):
    owner = add_user(factory, OWNER)
    quiz_id = add_quiz(factory, owner)
    solve(factory, quiz_id, add_user(factory, SOLVER), 7)

    at = open_screen(owner)
    at.button(key="my_quiz_hide").click().run()
    at.button(key="my_quiz_show").click().run()

    assert not at.exception
    assert my_quiz(factory, owner).hidden_by_owner is False
    assert len(list_visible_quizzes(factory)) == 1
    # Hiding keeps the attempts, so the ranking is the one it had before
    assert [
        (entry.rank, entry.nickname, entry.score)
        for entry in quiz_ranking(factory, quiz_id)
    ] == [(1, SOLVER, 7)]


def test_a_quiz_hidden_by_reports_says_why_and_offers_no_button(factory):
    owner = add_user(factory, OWNER)
    quiz_id = add_quiz(factory, owner)
    hide_by_reports(factory, quiz_id)

    at = open_screen(owner)

    assert not at.exception
    assert [error.value for error in at.error] == [
        "Three reports have hidden this quiz, and that cannot be undone."
    ]
    assert button_keys(at) == set()


def test_the_service_refusal_is_shown_as_it_is(factory):
    owner = add_user(factory, OWNER)
    quiz_id = add_quiz(factory, owner)
    hide_by_reports(factory, quiz_id)
    # The owner may still hide a quiz the reports have hidden, and only then does
    # the screen offer Show on a quiz the service will never show again
    set_hidden_by_owner(factory, quiz_id, owner, True)

    at = open_screen(owner)
    at.button(key="my_quiz_show").click().run()

    assert not at.exception
    assert [warning.value for warning in at.warning] == [
        "You have hidden this quiz, so it is not in the quiz list.",
        "A quiz hidden by reports cannot be shown again.",
    ]
    assert my_quiz(factory, owner).hidden_by_owner is True