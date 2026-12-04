import streamlit as st
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.ui.current_user import CurrentUser


def render(factory: sessionmaker[Session], user: CurrentUser) -> None:
    # Placeholder until #13 replaces this body; keep the signature unchanged
    st.header("My quiz")
    st.info("See the ranking of your quiz and hide or show it. This screen is not built yet (#13).")
