import math
from datetime import datetime, timezone

import streamlit as st
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.services.auth import EntryResult, EntryStatus, enter
from itm_arena.ui.current_user import log_in


def render_entry(factory: sessionmaker[Session]) -> None:
    st.header("Enter ITM Arena")
    st.caption(
        "A nickname that does not exist yet creates a new account. "
        "Check the spelling before you continue."
    )
    with st.form("entry_form"):
        nickname = st.text_input(
            "Nickname",
            key="entry_nickname",
            help="2 to 12 complete Korean syllables (such as 가, not ㄱ), English letters, or digits. It cannot be changed later.",
        )
        pin = st.text_input("PIN", key="entry_pin", type="password", max_chars=4, help="4 digits")
        submitted = st.form_submit_button("Enter", key="entry_submit")

    if not submitted:
        return

    now = datetime.now(timezone.utc)
    # Spaces around a nickname are a typing slip, not part of the name (#32 review)
    result = enter(factory, nickname.strip(), pin, now)
    if result.status in (EntryStatus.CREATED, EntryStatus.LOGGED_IN):
        log_in(result.user_id, result.nickname)
        st.rerun()
        return
    _show_failure(result, now)


def _show_failure(result: EntryResult, now: datetime) -> None:
    if result.status is EntryStatus.INVALID_FORMAT:
        for error in result.errors:
            st.error(error.message)
    elif result.status is EntryStatus.WRONG_PIN:
        st.error(
            "Incorrect PIN. If this is your first visit, "
            "this nickname is already taken; please choose another one."
        )
    elif result.status is EntryStatus.LOCKED:
        st.error(
            "Too many failed attempts. "
            f"Try again in {remaining_minutes(result.locked_until, now)} minute(s)."
        )


def remaining_minutes(locked_until: datetime, now: datetime) -> int:
    # Round up so the message never says 0 while the account is still locked
    seconds = (locked_until - now).total_seconds()
    return max(1, math.ceil(seconds / 60))