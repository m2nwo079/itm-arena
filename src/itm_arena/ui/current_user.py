from dataclasses import dataclass

import streamlit as st

# One prefixed key, so a widget such as text_input(key="nickname") on another
# screen cannot overwrite the logged-in user (#36 review)
CURRENT_USER_KEY = "itm_arena_current_user"


@dataclass(frozen=True)
class CurrentUser:
    user_id: int
    nickname: str


def log_in(user_id: int, nickname: str) -> None:
    st.session_state[CURRENT_USER_KEY] = CurrentUser(user_id, nickname)


def log_out() -> None:
    st.session_state.pop(CURRENT_USER_KEY, None)


def current_user() -> CurrentUser | None:
    # Other screens call this to find out who is logged in
    return st.session_state.get(CURRENT_USER_KEY)