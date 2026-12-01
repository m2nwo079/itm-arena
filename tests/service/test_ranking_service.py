import pytest

from itm_arena.db.models import Attempt
from itm_arena.db.repository import QuizRepository, UserRepository
from itm_arena.db.session import (
    create_session_factory,
    create_sqlite_engine,
    create_tables,
    session_scope,
)
from itm_arena.domain.errors import HiddenQuizError
from itm_arena.domain.types import QuestionDraft, QuizDraft
from itm_arena.services.moderation import report_quiz, set_hidden_by_owner
from itm_arena.services.ranking import quiz_ranking


@pytest.fixture
def factory():
    engine = create_sqlite_engine()
    create_tables(engine)
    return create_session_factory(engine)


def make_draft():
    question = QuestionDraft(text="Q", choices=["a", "b", "c", "d"], answer_index=0)
    return QuizDraft(questions=[question] * 10)


def add_user(factory, nickname):
    with session_scope(factory) as session:
        user = UserRepository(session).add(
            nickname=nickname, nickname_key=nickname.lower(), pin_hash="h", pin_salt="s"
        )
        return user.id


def add_quiz(factory, owner_id, title="quiz"):
    with session_scope(factory) as session:
        quiz = QuizRepository(session).create_with_questions(
            owner_id=owner_id, title=title, draft=make_draft()
        )
        return quiz.id


def solve(factory, quiz_id, nickname, score):
    with session_scope(factory) as session:
        session.add(
            Attempt(quiz_id=quiz_id, solver_id=add_user(factory, nickname), score=score)
        )


@pytest.fixture
def quiz(factory):
    owner = add_user(factory, "Owner")
    return owner, add_quiz(factory, owner)


def test_scores_are_ordered_and_a_tie_shares_a_rank(factory, quiz):
    _, quiz_id = quiz
    solve(factory, quiz_id, "Ara", 8)
    solve(factory, quiz_id, "Bora", 10)
    solve(factory, quiz_id, "Chan", 10)

    ranking = quiz_ranking(factory, quiz_id)

    # 10, 10, 8 -> 1, 1, 3
    assert [(entry.rank, entry.nickname, entry.score) for entry in ranking] == [
        (1, "Bora", 10),
        (1, "Chan", 10),
        (3, "Ara", 8),
    ]


def test_a_quiz_nobody_solved_has_an_empty_ranking(factory, quiz):
    _, quiz_id = quiz

    assert quiz_ranking(factory, quiz_id) == []


def test_only_attempts_on_that_quiz_are_counted(factory, quiz):
    _, quiz_id = quiz
    other = add_quiz(factory, add_user(factory, "Other"), "other quiz")
    solve(factory, quiz_id, "Ara", 4)
    solve(factory, other, "Bora", 9)

    assert [entry.nickname for entry in quiz_ranking(factory, quiz_id)] == ["Ara"]


def test_a_quiz_the_owner_hid_has_no_ranking(factory, quiz):
    owner, quiz_id = quiz
    solve(factory, quiz_id, "Ara", 8)
    set_hidden_by_owner(factory, quiz_id, owner, True)

    with pytest.raises(HiddenQuizError):
        quiz_ranking(factory, quiz_id)


def test_a_quiz_three_reports_hid_has_no_ranking(factory, quiz):
    _, quiz_id = quiz
    for number in range(3):
        report_quiz(factory, quiz_id, add_user(factory, f"Rep{number}"))

    with pytest.raises(HiddenQuizError):
        quiz_ranking(factory, quiz_id)


def test_a_quiz_that_does_not_exist_looks_hidden(factory):
    with pytest.raises(HiddenQuizError):
        quiz_ranking(factory, 999)


def test_the_ranking_comes_back_when_the_owner_shows_the_quiz(factory, quiz):
    owner, quiz_id = quiz
    solve(factory, quiz_id, "Ara", 8)

    set_hidden_by_owner(factory, quiz_id, owner, True)
    set_hidden_by_owner(factory, quiz_id, owner, False)

    assert [entry.score for entry in quiz_ranking(factory, quiz_id)] == [8]
