import streamlit as st
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.domain.types import MyQuizView
from itm_arena.services.ranking import my_quiz
from itm_arena.ui.current_user import CurrentUser


def render(factory: sessionmaker[Session], user: CurrentUser) -> None:
    st.header("My quiz")
    view = my_quiz(factory, user.user_id)
    if view is None:
        # Making one is the Make my quiz screen (#11), not this one
        st.info("You have not made a quiz yet. Make one in Make my quiz.")
        return
    _render_quiz(view)


def _render_quiz(view: MyQuizView) -> None:
    # The questions and the answers are not shown here, only the title and the counts
    with st.container(border=True):
        st.markdown(f"**{view.title}**")
        st.caption(f"Solved {view.attempt_count} times · {view.report_count} reports")
        _render_status(view)


def _render_status(view: MyQuizView) -> None:
    # Both flags can be true at once, because the owner may also hide a quiz
    # that three reports have already hidden
    if view.hidden_by_reports:
        st.error("Three reports have hidden this quiz, and that cannot be undone.")
    if view.hidden_by_owner:
        st.warning("You have hidden this quiz, so it is not in the quiz list.")
    if not view.hidden_by_owner and not view.hidden_by_reports:
        st.success("This quiz is in the quiz list.")