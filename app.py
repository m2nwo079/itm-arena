import sys
from pathlib import Path

# The package lives in src/ and is not installed, so make it importable
# for "streamlit run app.py" the same way pytest does with pythonpath
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import streamlit as st

from itm_arena.ui.current_user import current_user, log_out
from itm_arena.ui.entry import render_entry
from itm_arena.ui.navigation import build_pages
from itm_arena.ui.resources import database_url, get_session_factory

st.set_page_config(page_title="ITM Arena")
st.title("ITM Arena")

factory = get_session_factory(database_url())
user = current_user()

if user is None:
    render_entry(factory)
else:
    with st.sidebar:
        st.write(f"Logged in as **{user.nickname}**")
        if st.button("Log out", key="logout"):
            log_out()
            st.rerun()
    st.navigation(build_pages(factory, user)).run()
