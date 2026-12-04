"""Quiz creation and solving rules (#7), and the result of a saved attempt (#12).

One quiz per user, no solving your own quiz, and one attempt per quiz. The
checks here give a clear error first; the UNIQUE constraints in the database
are the final guard when two requests arrive at the same moment, and their
errors are turned into the same rule errors.
"""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.db.models import Quiz
from itm_arena.db.repository import AttemptRepository, QuizRepository
from itm_arena.db.session import session_scope
from itm_arena.domain.errors import (
    AlreadyAttemptedError,
    HiddenQuizError,
    OwnQuizError,
    QuizAlreadyExistsError,
)
from itm_arena.domain.grading import grade_submission
from itm_arena.domain.types import (
    AttemptResult,
    GradeResult,
    QuestionResult,
    QuestionView,
    QuizDraft,
    SubmittedAnswer,
)


def quiz_title(nickname: str) -> str:
    # Every quiz is about its owner, so the title always follows the nickname
    return f"{nickname}'s quiz"


def create_quiz(
    factory: sessionmaker[Session], owner_id: int, owner_nickname: str, draft: QuizDraft
) -> int:
    # Save the owner's only quiz with its ten questions; returns the new quiz id
    with session_scope(factory) as session:
        quizzes = QuizRepository(session)
        if quizzes.get_by_owner(owner_id) is not None:
            raise QuizAlreadyExistsError("You already have a quiz.")
        try:
            quiz = quizzes.create_with_questions(
                owner_id=owner_id, title=quiz_title(owner_nickname), draft=draft
            )
        except IntegrityError:
            # Another request may have saved a quiz after the check above
            session.rollback()
            if quizzes.get_by_owner(owner_id) is not None:
                raise QuizAlreadyExistsError("You already have a quiz.") from None
            raise
        return quiz.id


def start_attempt(
    factory: sessionmaker[Session], quiz_id: int, solver_id: int
) -> list[QuestionView]:
    # Checks the rules before the questions are shown; submit checks them again
    with session_scope(factory) as session:
        _check_can_solve(session, quiz_id, solver_id)
        return QuizRepository(session).list_question_views(quiz_id)


def submit_attempt(
    factory: sessionmaker[Session],
    quiz_id: int,
    solver_id: int,
    answers: list[SubmittedAnswer],
) -> GradeResult:
    # Grade the answers and save the attempt; returns the result for the result screen
    with session_scope(factory) as session:
        _check_can_solve(session, quiz_id, solver_id)
        result = grade_submission(QuizRepository(session).list_answer_keys(quiz_id), answers)
        attempts = AttemptRepository(session)
        try:
            attempts.add_with_answers(
                quiz_id=quiz_id, solver_id=solver_id, answers=answers, result=result
            )
        except IntegrityError:
            # Another submission may have been saved after the check above
            session.rollback()
            if attempts.has_attempted(quiz_id, solver_id):
                raise AlreadyAttemptedError("You have already solved this quiz.") from None
            raise
        return result


def attempt_result(
    factory: sessionmaker[Session], quiz_id: int, solver_id: int
) -> AttemptResult | None:
    # The solver's saved attempt with the correct answers, or None before they submit
    with session_scope(factory) as session:
        _get_visible_quiz(session, quiz_id)
        attempts = AttemptRepository(session)
        attempt = attempts.get_for_solver(quiz_id, solver_id)
        if attempt is None:
            # The correct answers stay on the server until the attempt is saved
            return None
        quizzes = QuizRepository(session)
        correct = {key.question_id: key.answer_index for key in quizzes.list_answer_keys(quiz_id)}
        chosen = {answer.question_id: answer for answer in attempts.list_answers(attempt.id)}
        return AttemptResult(
            score=attempt.score,
            questions=[
                QuestionResult(
                    position=view.position,
                    text=view.text,
                    choices=view.choices,
                    selected_index=chosen[view.question_id].selected_index,
                    correct_index=correct[view.question_id],
                    is_correct=chosen[view.question_id].is_correct,
                )
                for view in quizzes.list_question_views(quiz_id)
            ],
        )


def _get_visible_quiz(session: Session, quiz_id: int) -> Quiz:
    quiz = QuizRepository(session).get(quiz_id)
    if quiz is None or not quiz.is_visible:
        # A missing quiz looks the same as a hidden one to the user, as in #15
        raise HiddenQuizError("This quiz is not available.")
    return quiz


def _check_can_solve(session: Session, quiz_id: int, solver_id: int) -> Quiz:
    quiz = _get_visible_quiz(session, quiz_id)
    if quiz.owner_id == solver_id:
        raise OwnQuizError("You cannot solve your own quiz.")
    if AttemptRepository(session).has_attempted(quiz_id, solver_id):
        raise AlreadyAttemptedError("You have already solved this quiz.")
    return quiz
