from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.db.models import Attempt, Report
from itm_arena.db.session import session_scope
from itm_arena.services.moderation import list_visible_quizzes


@dataclass(frozen=True)
class QuizListRow:
    quiz_id: int
    title: str
    is_own: bool
    solved: bool
    reported: bool


def list_quiz_rows(factory: sessionmaker[Session], user_id: int) -> list[QuizListRow]:
    # Visible quizzes newest first, each marked for the user viewing the list
    quizzes = list_visible_quizzes(factory)
    with session_scope(factory) as session:
        solved_ids = set(
            session.scalars(select(Attempt.quiz_id).where(Attempt.solver_id == user_id))
        )
        reported_ids = set(
            session.scalars(select(Report.quiz_id).where(Report.reporter_id == user_id))
        )
    return [
        QuizListRow(
            quiz_id=quiz.id,
            title=quiz.title,
            is_own=quiz.owner_id == user_id,
            solved=quiz.id in solved_ids,
            reported=quiz.id in reported_ids,
        )
        for quiz in quizzes
    ]
