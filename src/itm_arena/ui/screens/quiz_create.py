import streamlit as st
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.ui.current_user import CurrentUser


def render(factory: sessionmaker[Session], user: CurrentUser) -> None:
    # Placeholder until #11 replaces this body; keep the signature unchanged
    st.header("Make my quiz")
    st.info("Write 10 questions and confirm them before submitting. This screen is not built yet (#11).")
