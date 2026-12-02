import os

import streamlit as st
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.db.session import create_session_factory, create_sqlite_engine, create_tables

DATABASE_URL_ENV = "ITM_ARENA_DATABASE_URL"
DEFAULT_DATABASE_URL = "sqlite+pysqlite:///itm_arena.db"


def database_url() -> str:
    # Tests point this at a temporary file; demo mode (#2) may change the default
    return os.environ.get(DATABASE_URL_ENV, DEFAULT_DATABASE_URL)


@st.cache_resource
def get_session_factory(url: str) -> sessionmaker[Session]:
    # Cached per URL so every rerun and every user shares one engine
    engine = create_sqlite_engine(url)
    create_tables(engine)
    return create_session_factory(engine)