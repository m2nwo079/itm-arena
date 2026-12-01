import streamlit as st
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.ui.current_user import CurrentUser


def render(factory: sessionmaker[Session], user: CurrentUser) -> None:
    # Placeholder until #10 replaces this body; keep the signature unchanged
    st.header("Quizzes")
    st.info("Show visible quizzes, newest first, and mark the ones you have solved. This screen is not built yet (#10).")
