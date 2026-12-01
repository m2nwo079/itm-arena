from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.db.models import Quiz
from itm_arena.db.repository import ReportRepository
from itm_arena.db.session import session_scope
from itm_arena.domain.errors import (
    AlreadyReportedError,
    HiddenQuizError,
    NotQuizOwnerError,
    OwnQuizError,
)
from itm_arena.domain.visibility import ensure_quiz_visible, should_hide_by_reports


def report_quiz(factory: sessionmaker[Session], quiz_id: int, reporter_id: int) -> int:
    # Record a report and hide the quiz on the third one; returns the new count
    with session_scope(factory) as session:
        quiz = _get_quiz(session, quiz_id)
        ensure_quiz_visible(quiz.hidden_by_owner, quiz.hidden_by_reports)
        if quiz.owner_id == reporter_id:
            raise OwnQuizError("You cannot report your own quiz.")

        reports = ReportRepository(session)
        if reports.exists(quiz_id, reporter_id):
            raise AlreadyReportedError("You have already reported this quiz.")
        try:
            count = reports.add(quiz=quiz, reporter_id=reporter_id)
        except IntegrityError as error:
            # Two reports from the same user arrived at the same moment
            raise AlreadyReportedError("You have already reported this quiz.") from error

        if should_hide_by_reports(count):
            quiz.hidden_by_reports = True
        return count


def set_hidden_by_owner(
    factory: sessionmaker[Session], quiz_id: int, user_id: int, hidden: bool
) -> None:
    with session_scope(factory) as session:
        quiz = _get_quiz(session, quiz_id)
        if quiz.owner_id != user_id:
            raise NotQuizOwnerError("Only the owner can hide or show this quiz.")
        if not hidden and quiz.hidden_by_reports:
            raise HiddenQuizError("A quiz hidden by reports cannot be shown again.")
        quiz.hidden_by_owner = hidden


def list_visible_quizzes(factory: sessionmaker[Session]) -> list[Quiz]:
    # Newest first, for the quiz list screen (#10)
    with session_scope(factory) as session:
        statement = (
            select(Quiz)
            .where(Quiz.hidden_by_owner.is_(False), Quiz.hidden_by_reports.is_(False))
            .order_by(Quiz.created_at.desc(), Quiz.id.desc())
        )
        return list(session.scalars(statement))


def _get_quiz(session: Session, quiz_id: int) -> Quiz:
    quiz = session.get(Quiz, quiz_id)
    if quiz is None:
        # A missing quiz looks the same as a hidden one to the user
        raise HiddenQuizError("This quiz is not available.")
    return quiz