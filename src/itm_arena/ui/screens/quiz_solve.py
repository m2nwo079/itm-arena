import streamlit as st
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.ui.current_user import CurrentUser


def render(factory: sessionmaker[Session], user: CurrentUser) -> None:
    # Placeholder until #12 replaces this body; keep the signature unchanged
    st.header("Solve")
    st.info("Solve the selected quiz once and see the result. This screen is not built yet (#12).")
