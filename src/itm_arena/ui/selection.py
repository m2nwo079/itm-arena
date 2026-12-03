import streamlit as st

# Kept apart from navigation.py so that screens can import these helpers
# without a circular import (navigation.py imports every screen module)
SELECTED_QUIZ_KEY = "itm_arena_selected_quiz_id"
PAGES_KEY = "itm_arena_pages_by_path"


def remember_pages(pages_by_path: dict) -> None:
    st.session_state[PAGES_KEY] = pages_by_path


def open_quiz(quiz_id: int, url_path: str) -> None:
    # For example, the quiz list calls open_quiz(quiz.id, "solve")
    st.session_state[SELECTED_QUIZ_KEY] = quiz_id
    st.switch_page(st.session_state[PAGES_KEY][url_path])


def selected_quiz_id() -> int | None:
    return st.session_state.get(SELECTED_QUIZ_KEY)