from sqlalchemy.orm import Session, sessionmaker

from itm_arena.db.models import Quiz
from itm_arena.db.repository import AttemptRepository
from itm_arena.db.session import session_scope
from itm_arena.domain.errors import HiddenQuizError
from itm_arena.domain.ranking import rank_entries
from itm_arena.domain.types import RankedEntry
from itm_arena.domain.visibility import ensure_quiz_visible


def quiz_ranking(factory: sessionmaker[Session], quiz_id: int) -> list[RankedEntry]:
    """Everyone who has solved this quiz, best score first (#13).

    A hidden quiz has no ranking, so this refuses it the same way solving
    does. A quiz nobody has solved yet gives an empty list, not an error.
    """
    with session_scope(factory) as session:
        quiz = session.get(Quiz, quiz_id)
        if quiz is None:
            # A missing quiz looks the same as a hidden one to the user
            raise HiddenQuizError("This quiz is not available.")
        ensure_quiz_visible(quiz.hidden_by_owner, quiz.hidden_by_reports)

        scores = AttemptRepository(session).list_scores(quiz_id)
        return rank_entries(scores)
