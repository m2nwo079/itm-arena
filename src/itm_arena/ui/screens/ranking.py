import streamlit as st
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.ui.current_user import CurrentUser
from itm_arena.domain.errors import ArenaError
from itm_arena.domain.types import RankedEntry
from itm_arena.services.ranking import quiz_ranking
from itm_arena.ui.selection import selected_quiz_id


def render(factory: sessionmaker[Session], user: CurrentUser) -> None:
    # Anyone may read a ranking, so the signed-in user is not used here.
    # The signature stays as navigation.py (#38) expects it.
    st.header("Ranking")
    quiz_id = selected_quiz_id()
    if quiz_id is None:
        st.info("Choose a quiz on the Quizzes page in the sidebar first.")
        return
    try:
        entries = quiz_ranking(factory, quiz_id)
    except ArenaError as error:
        # Hidden by its owner, hidden by reports, or gone: show the service's message as it is
        st.warning(str(error))
        return
    if not entries:
        st.info("Nobody has solved this quiz yet.")
        return
    _render_table(entries)


def _render_table(entries: list[RankedEntry]) -> None:
    # Nicknames and scores only: questions, answers and PINs never reach this screen.
    # Tied scores keep the rank rank_scores gave them, so 10, 10, 8 shows as 1, 1, 3.
    st.dataframe(
        [
            {"Rank": entry.rank, "Nickname": entry.nickname, "Score": entry.score}
            for entry in entries
        ],
        hide_index=True,
    )