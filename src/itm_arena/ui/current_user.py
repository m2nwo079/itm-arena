from dataclasses import dataclass

import streamlit as st

_USER_ID_KEY = "user_id"
_NICKNAME_KEY = "nickname"


@dataclass(frozen=True)
class CurrentUser:
    user_id: int
    nickname: str


def log_in(user_id: int, nickname: str) -> None:
    st.session_state[_USER_ID_KEY] = user_id
    st.session_state[_NICKNAME_KEY] = nickname


def log_out() -> None:
    st.session_state.pop(_USER_ID_KEY, None)
    st.session_state.pop(_NICKNAME_KEY, None)


def current_user() -> CurrentUser | None:
    # Other screens call this to find out who is logged in
    if _USER_ID_KEY not in st.session_state:
        return None
    return CurrentUser(st.session_state[_USER_ID_KEY], st.session_state[_NICKNAME_KEY])