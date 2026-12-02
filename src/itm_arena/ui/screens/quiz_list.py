import streamlit as st
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.services.quiz_list import QuizListRow, list_quiz_rows
from itm_arena.ui.current_user import CurrentUser
from itm_arena.ui.selection import open_quiz


def render(factory: sessionmaker[Session], user: CurrentUser) -> None:
    st.header("Quizzes")
    rows = list_quiz_rows(factory, user.user_id)
    if not rows:
        st.info("No quizzes yet. Be the first to make one in Make my quiz.")
        return
    for row in rows:
        _render_row(row)


def _render_row(row: QuizListRow) -> None:
    with st.container(border=True):
        st.markdown(f"**{row.title}**")
        if row.is_own:
            st.caption("Your quiz")
        elif row.solved:
            st.caption("Solved")
        solve_column, ranking_column = st.columns(2)
        # Solving is allowed once, and never on your own quiz
        if not row.is_own and not row.solved:
            if solve_column.button("Solve", key=f"quiz_list_solve_{row.quiz_id}"):
                open_quiz(row.quiz_id, "solve")
        if ranking_column.button("Ranking", key=f"quiz_list_ranking_{row.quiz_id}"):
            open_quiz(row.quiz_id, "ranking")