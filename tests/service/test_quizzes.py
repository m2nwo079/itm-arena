"""Service tests for quiz creation and solving rules (#7) and attempt results (#12)."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from itm_arena.db.models import Attempt, AttemptAnswer, Quiz
from itm_arena.db.repository import AttemptRepository, QuizRepository, UserRepository
from itm_arena.db.session import (
    create_session_factory,
    create_sqlite_engine,
    create_tables,
    session_scope,
)
from itm_arena.domain.errors import (
    AlreadyAttemptedError,
    HiddenQuizError,
    InvalidSubmissionError,
    OwnQuizError,
    QuizAlreadyExistsError,
)
from itm_arena.domain.types import QuestionDraft, QuizDraft, SubmittedAnswer
from itm_arena.services.quizzes import (
    attempt_result,
    create_quiz,
    start_attempt,
    submit_attempt,
)


@pytest.fixture
def factory():
    engine = create_sqlite_engine()
    create_tables(engine)
    return create_session_factory(engine)


def make_draft(answer_index=0):
    question = QuestionDraft(text="Q", choices=["a", "b", "c", "d"], answer_index=answer_index)
    return QuizDraft(questions=[question] * 10)


def add_user(factory, nickname):
    with session_scope(factory) as session:
        user = UserRepository(session).add(
            nickname=nickname, nickname_key=nickname.lower(), pin_hash="h", pin_salt="s"
        )
        return user.id


def count(factory, model):
    with factory() as session:
        return session.scalar(select(func.count()).select_from(model))


def hide(factory, quiz_id, *, by_owner=False, by_reports=False):
    with session_scope(factory) as session:
        quiz = session.get(Quiz, quiz_id)
        assert quiz is not None
        quiz.hidden_by_owner = by_owner
        quiz.hidden_by_reports = by_reports


def answers_with(views, correct_count):
    # The first correct_count answers pick the right choice (0); the rest pick 1
    return [
        SubmittedAnswer(question_id=view.question_id, selected_index=0 if i < correct_count else 1)
        for i, view in enumerate(views)
    ]


@pytest.fixture
def setup(factory):
    owner_id = add_user(factory, "Mina")
    solver_id = add_user(factory, "jun")
    quiz_id = create_quiz(factory, owner_id, "Mina", make_draft())
    return quiz_id, owner_id, solver_id


# Creating a quiz

def test_create_quiz_saves_ten_questions_under_the_owner_title(factory, setup):
    quiz_id, owner_id, _ = setup
    with factory() as session:
        quiz = session.get(Quiz, quiz_id)
        assert quiz.owner_id == owner_id
        assert quiz.title == "Mina's quiz"
        assert len(QuizRepository(session).list_question_views(quiz_id)) == 10


def test_second_quiz_by_the_same_user_is_rejected(factory, setup):
    _, owner_id, _ = setup
    with pytest.raises(QuizAlreadyExistsError):
        create_quiz(factory, owner_id, "Mina", make_draft())
    assert count(factory, Quiz) == 1


def test_simultaneous_second_quiz_is_reported_as_already_exists(factory, setup, monkeypatch):
    # Simulates a second request that passed the check before the first was saved
    _, owner_id, _ = setup
    original = QuizRepository.get_by_owner
    calls = []

    def first_check_misses(self, owner):
        calls.append(owner)
        return None if len(calls) == 1 else original(self, owner)

    monkeypatch.setattr(QuizRepository, "get_by_owner", first_check_misses)
    with pytest.raises(QuizAlreadyExistsError):
        create_quiz(factory, owner_id, "Mina", make_draft())
    assert count(factory, Quiz) == 1


def test_other_database_errors_are_not_reported_as_already_exists(factory):
    # An answer_index outside 0 to 3 breaks a CHECK constraint, not the one-quiz rule
    owner_id = add_user(factory, "hana")
    with pytest.raises(IntegrityError):
        create_quiz(factory, owner_id, "hana", make_draft(answer_index=7))
    assert count(factory, Quiz) == 0


# Starting an attempt

def test_start_attempt_returns_ten_questions_without_answers(factory, setup):
    quiz_id, _, solver_id = setup
    views = start_attempt(factory, quiz_id, solver_id)
    assert [view.position for view in views] == list(range(1, 11))
    assert not hasattr(views[0], "answer_index")


def test_owner_cannot_start_their_own_quiz(factory, setup):
    quiz_id, owner_id, _ = setup
    with pytest.raises(OwnQuizError):
        start_attempt(factory, quiz_id, owner_id)


@pytest.mark.parametrize("by_owner, by_reports", [(True, False), (False, True)])
def test_hidden_quiz_cannot_be_started(factory, setup, by_owner, by_reports):
    quiz_id, _, solver_id = setup
    hide(factory, quiz_id, by_owner=by_owner, by_reports=by_reports)
    with pytest.raises(HiddenQuizError):
        start_attempt(factory, quiz_id, solver_id)


def test_missing_quiz_looks_hidden(factory, setup):
    quiz_id, _, solver_id = setup
    with pytest.raises(HiddenQuizError):
        start_attempt(factory, quiz_id + 1, solver_id)


# Submitting an attempt

def test_submit_grades_and_saves_the_attempt(factory, setup):
    quiz_id, _, solver_id = setup
    views = start_attempt(factory, quiz_id, solver_id)
    result = submit_attempt(factory, quiz_id, solver_id, answers_with(views, 7))
    assert result.score == 7
    with factory() as session:
        attempt = AttemptRepository(session).get_for_solver(quiz_id, solver_id)
        assert attempt is not None
        assert attempt.score == 7
        stored = AttemptRepository(session).list_answers(attempt.id)
        assert [answer.is_correct for answer in stored] == [True] * 7 + [False] * 3


def test_second_attempt_is_rejected(factory, setup):
    quiz_id, _, solver_id = setup
    views = start_attempt(factory, quiz_id, solver_id)
    submit_attempt(factory, quiz_id, solver_id, answers_with(views, 10))
    with pytest.raises(AlreadyAttemptedError):
        start_attempt(factory, quiz_id, solver_id)
    with pytest.raises(AlreadyAttemptedError):
        submit_attempt(factory, quiz_id, solver_id, answers_with(views, 10))
    assert count(factory, Attempt) == 1


def test_simultaneous_second_submit_is_reported_as_already_attempted(factory, setup, monkeypatch):
    # Simulates a second submission that passed the check before the first was saved
    quiz_id, _, solver_id = setup
    views = start_attempt(factory, quiz_id, solver_id)
    submit_attempt(factory, quiz_id, solver_id, answers_with(views, 10))

    original = AttemptRepository.has_attempted
    calls = []

    def first_check_misses(self, quiz, solver):
        calls.append(solver)
        return False if len(calls) == 1 else original(self, quiz, solver)

    monkeypatch.setattr(AttemptRepository, "has_attempted", first_check_misses)
    with pytest.raises(AlreadyAttemptedError):
        submit_attempt(factory, quiz_id, solver_id, answers_with(views, 10))
    assert count(factory, Attempt) == 1


def test_owner_cannot_submit_on_their_own_quiz(factory, setup):
    quiz_id, owner_id, solver_id = setup
    views = start_attempt(factory, quiz_id, solver_id)
    with pytest.raises(OwnQuizError):
        submit_attempt(factory, quiz_id, owner_id, answers_with(views, 10))
    assert count(factory, Attempt) == 0


def test_quiz_hidden_after_start_rejects_the_submit(factory, setup):
    quiz_id, _, solver_id = setup
    views = start_attempt(factory, quiz_id, solver_id)
    hide(factory, quiz_id, by_reports=True)
    with pytest.raises(HiddenQuizError):
        submit_attempt(factory, quiz_id, solver_id, answers_with(views, 10))
    assert count(factory, Attempt) == 0


def test_invalid_submission_saves_nothing(factory, setup):
    quiz_id, _, solver_id = setup
    views = start_attempt(factory, quiz_id, solver_id)
    with pytest.raises(InvalidSubmissionError):
        submit_attempt(factory, quiz_id, solver_id, answers_with(views, 10)[:9])
    assert count(factory, Attempt) == 0
    assert count(factory, AttemptAnswer) == 0


# Showing the result

def make_varied_draft():
    # Question at position p has its correct answer at (p - 1) % 4
    return QuizDraft(
        questions=[
            QuestionDraft(text=f"Q{i + 1}", choices=["a", "b", "c", "d"], answer_index=i % 4)
            for i in range(10)
        ]
    )


def test_result_is_none_before_submitting(factory, setup):
    quiz_id, _, solver_id = setup
    start_attempt(factory, quiz_id, solver_id)
    assert attempt_result(factory, quiz_id, solver_id) is None


def test_result_shows_each_question_with_the_chosen_and_correct_answer(factory, setup):
    _, _, solver_id = setup
    owner_id = add_user(factory, "hana")
    quiz_id = create_quiz(factory, owner_id, "hana", make_varied_draft())
    views = start_attempt(factory, quiz_id, solver_id)
    # Right on the first six questions, one choice off on the last four
    answers = [
        SubmittedAnswer(
            question_id=view.question_id,
            selected_index=(view.position - 1) % 4 if view.position <= 6 else view.position % 4,
        )
        for view in views
    ]
    submit_attempt(factory, quiz_id, solver_id, answers)

    result = attempt_result(factory, quiz_id, solver_id)

    assert result is not None
    assert result.score == 6
    assert [q.position for q in result.questions] == list(range(1, 11))
    assert [q.text for q in result.questions] == [f"Q{p}" for p in range(1, 11)]
    assert [q.correct_index for q in result.questions] == [(p - 1) % 4 for p in range(1, 11)]
    assert [q.selected_index for q in result.questions] == [
        (p - 1) % 4 if p <= 6 else p % 4 for p in range(1, 11)
    ]
    assert [q.is_correct for q in result.questions] == [True] * 6 + [False] * 4


def test_result_is_the_same_when_opened_again(factory, setup):
    quiz_id, _, solver_id = setup
    views = start_attempt(factory, quiz_id, solver_id)
    submit_attempt(factory, quiz_id, solver_id, answers_with(views, 7))
    assert attempt_result(factory, quiz_id, solver_id) == attempt_result(
        factory, quiz_id, solver_id
    )


def test_result_belongs_only_to_the_solver(factory, setup):
    quiz_id, owner_id, solver_id = setup
    other_id = add_user(factory, "suk")
    views = start_attempt(factory, quiz_id, solver_id)
    submit_attempt(factory, quiz_id, solver_id, answers_with(views, 10))
    assert attempt_result(factory, quiz_id, other_id) is None
    assert attempt_result(factory, quiz_id, owner_id) is None


def test_result_of_a_hidden_quiz_is_refused(factory, setup):
    quiz_id, _, solver_id = setup
    views = start_attempt(factory, quiz_id, solver_id)
    submit_attempt(factory, quiz_id, solver_id, answers_with(views, 10))
    hide(factory, quiz_id, by_reports=True)
    with pytest.raises(HiddenQuizError):
        attempt_result(factory, quiz_id, solver_id)
