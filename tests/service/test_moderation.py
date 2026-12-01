import pytest
from sqlalchemy import func, select

from itm_arena.db.models import Attempt, Quiz
from itm_arena.db.repository import QuizRepository, UserRepository
from itm_arena.db.session import (
    create_session_factory,
    create_sqlite_engine,
    create_tables,
    session_scope,
)
from itm_arena.domain.errors import (
    AlreadyReportedError,
    HiddenQuizError,
    NotQuizOwnerError,
    OwnQuizError,
)
from itm_arena.domain.types import QuestionDraft, QuizDraft
from itm_arena.services.moderation import (
    list_visible_quizzes,
    report_quiz,
    set_hidden_by_owner,
)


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


def read_quiz(factory, quiz_id):
    with factory() as session:
        return session.get(Quiz, quiz_id)


@pytest.fixture
def setup(factory):
    owner = add_user(factory, "Owner")
    others = [add_user(factory, f"User{i}") for i in range(4)]
    quiz_id = add_quiz(factory, owner)
    return owner, others, quiz_id


def test_first_two_reports_keep_the_quiz_visible(factory, setup):
    _, others, quiz_id = setup

    counts = [report_quiz(factory, quiz_id, user) for user in others[:2]]

    assert counts == [1, 2]
    quiz = read_quiz(factory, quiz_id)
    assert quiz.report_count == 2
    assert quiz.hidden_by_reports is False


def test_third_report_hides_the_quiz(factory, setup):
    _, others, quiz_id = setup

    for user in others[:3]:
        report_quiz(factory, quiz_id, user)

    quiz = read_quiz(factory, quiz_id)
    assert quiz.report_count == 3
    assert quiz.hidden_by_reports is True


def test_same_user_cannot_report_twice(factory, setup):
    _, others, quiz_id = setup
    report_quiz(factory, quiz_id, others[0])

    with pytest.raises(AlreadyReportedError):
        report_quiz(factory, quiz_id, others[0])

    assert read_quiz(factory, quiz_id).report_count == 1


def test_owner_cannot_report_own_quiz(factory, setup):
    owner, _, quiz_id = setup

    with pytest.raises(OwnQuizError):
        report_quiz(factory, quiz_id, owner)

    assert read_quiz(factory, quiz_id).report_count == 0


def test_hidden_quiz_cannot_be_reported(factory, setup):
    owner, others, quiz_id = setup
    set_hidden_by_owner(factory, quiz_id, owner, True)

    with pytest.raises(HiddenQuizError):
        report_quiz(factory, quiz_id, others[0])


def test_missing_quiz_cannot_be_reported(factory, setup):
    _, others, _ = setup

    with pytest.raises(HiddenQuizError):
        report_quiz(factory, 999, others[0])


def test_owner_can_hide_and_show(factory, setup):
    owner, _, quiz_id = setup

    set_hidden_by_owner(factory, quiz_id, owner, True)
    assert read_quiz(factory, quiz_id).hidden_by_owner is True

    set_hidden_by_owner(factory, quiz_id, owner, False)
    assert read_quiz(factory, quiz_id).hidden_by_owner is False


def test_other_user_cannot_hide(factory, setup):
    _, others, quiz_id = setup

    with pytest.raises(NotQuizOwnerError):
        set_hidden_by_owner(factory, quiz_id, others[0], True)

    assert read_quiz(factory, quiz_id).hidden_by_owner is False


def test_owner_cannot_show_a_quiz_hidden_by_reports(factory, setup):
    owner, others, quiz_id = setup
    for user in others[:3]:
        report_quiz(factory, quiz_id, user)

    with pytest.raises(HiddenQuizError):
        set_hidden_by_owner(factory, quiz_id, owner, False)

    assert read_quiz(factory, quiz_id).hidden_by_reports is True


def test_list_excludes_hidden_quizzes_newest_first(factory):
    owners = [add_user(factory, f"Owner{i}") for i in range(3)]
    reporters = [add_user(factory, f"Rep{i}") for i in range(3)]
    first, second, third = (add_quiz(factory, owner, f"q{i}") for i, owner in enumerate(owners))
    set_hidden_by_owner(factory, second, owners[1], True)
    for user in reporters:
        report_quiz(factory, third, user)

    assert [quiz.id for quiz in list_visible_quizzes(factory)] == [first]

    set_hidden_by_owner(factory, second, owners[1], False)
    assert [quiz.id for quiz in list_visible_quizzes(factory)] == [second, first]


def test_attempts_are_kept_while_the_quiz_is_hidden(factory, setup):
    owner, others, quiz_id = setup
    with session_scope(factory) as session:
        session.add(Attempt(quiz_id=quiz_id, solver_id=others[0], score=7))

    set_hidden_by_owner(factory, quiz_id, owner, True)
    set_hidden_by_owner(factory, quiz_id, owner, False)

    with factory() as session:
        scores = session.scalars(select(Attempt.score).where(Attempt.quiz_id == quiz_id)).all()
        count = session.scalar(select(func.count()).select_from(Attempt))
    assert scores == [7]
    assert count == 1
    