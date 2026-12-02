import pytest

from itm_arena.db.models import Attempt
from itm_arena.db.repository import QuizRepository, UserRepository
from itm_arena.db.session import (
    create_session_factory,
    create_sqlite_engine,
    create_tables,
    session_scope,
)
from itm_arena.domain.types import QuestionDraft, QuizDraft
from itm_arena.services.moderation import report_quiz, set_hidden_by_owner
from itm_arena.services.quiz_list import QuizListRow, list_quiz_rows


@pytest.fixture
def factory():
    engine = create_sqlite_engine()
    create_tables(engine)
    return create_session_factory(engine)


def add_user(factory, nickname):
    with session_scope(factory) as session:
        user = UserRepository(session).add(
            nickname=nickname, nickname_key=nickname.lower(), pin_hash="h", pin_salt="s"
        )
        return user.id


def add_quiz(factory, owner_id, title):
    question = QuestionDraft(text="Q", choices=["a", "b", "c", "d"], answer_index=0)
    with session_scope(factory) as session:
        quiz = QuizRepository(session).create_with_questions(
            owner_id=owner_id, title=title, draft=QuizDraft(questions=[question] * 10)
        )
        return quiz.id


def add_attempt(factory, quiz_id, solver_id):
    with session_scope(factory) as session:
        session.add(Attempt(quiz_id=quiz_id, solver_id=solver_id, score=5))


@pytest.fixture
def people(factory):
    return {name: add_user(factory, name) for name in ["Minwoo", "Byunghwa", "Mingyu"]}


def test_empty_list(factory, people):
    assert list_quiz_rows(factory, people["Minwoo"]) == []


def test_rows_are_newest_first_and_marked_for_the_viewer(factory, people):
    own = add_quiz(factory, people["Minwoo"], "Quiz about Minwoo")
    solved = add_quiz(factory, people["Byunghwa"], "Quiz about Byunghwa")
    fresh = add_quiz(factory, people["Mingyu"], "Quiz about Mingyu")
    add_attempt(factory, solved, people["Minwoo"])

    rows = list_quiz_rows(factory, people["Minwoo"])

    assert rows == [
        QuizListRow(fresh, "Quiz about Mingyu", is_own=False, solved=False, reported=False),
        QuizListRow(solved, "Quiz about Byunghwa", is_own=False, solved=True, reported=False),
        QuizListRow(own, "Quiz about Minwoo", is_own=True, solved=False, reported=False),
    ]


def test_marks_depend_on_who_is_viewing(factory, people):
    quiz = add_quiz(factory, people["Byunghwa"], "Quiz about Byunghwa")
    add_attempt(factory, quiz, people["Minwoo"])

    [owner_view] = list_quiz_rows(factory, people["Byunghwa"])
    [other_view] = list_quiz_rows(factory, people["Mingyu"])

    assert (owner_view.is_own, owner_view.solved) == (True, False)
    assert (other_view.is_own, other_view.solved) == (False, False)


def test_hidden_quizzes_are_not_listed(factory, people):
    add_quiz(factory, people["Minwoo"], "Quiz about Minwoo")
    hidden = add_quiz(factory, people["Byunghwa"], "Quiz about Byunghwa")
    set_hidden_by_owner(factory, hidden, people["Byunghwa"], True)

    rows = list_quiz_rows(factory, people["Mingyu"])

    assert [row.title for row in rows] == ["Quiz about Minwoo"]


def test_reported_mark_depends_on_who_reported(factory, people):
    quiz = add_quiz(factory, people["Byunghwa"], "Quiz about Byunghwa")
    report_quiz(factory, quiz, people["Minwoo"])

    [reporter_view] = list_quiz_rows(factory, people["Minwoo"])
    [other_view] = list_quiz_rows(factory, people["Mingyu"])

    assert reporter_view.reported is True
    assert other_view.reported is False
