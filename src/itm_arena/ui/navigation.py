from collections.abc import Callable
from dataclasses import dataclass

import streamlit as st
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.ui.current_user import CurrentUser
from itm_arena.ui.screens import my_quiz, quiz_create, quiz_list, quiz_solve, ranking

SELECTED_QUIZ_KEY = "itm_arena_selected_quiz_id"
_PAGES_KEY = "itm_arena_pages_by_path"

Render = Callable[[sessionmaker[Session], CurrentUser], None]


@dataclass(frozen=True)
class Screen:
    url_path: str
    title: str
    render: Render
    # Hidden screens need a selected quiz, so they are opened with open_quiz
    hidden: bool = False


# The first screen is shown right after login.
# Each screen owner edits only their own module in ui/screens.
SCREENS = [
    Screen("quizzes", "Quizzes", quiz_list.render),
    Screen("make", "Make my quiz", quiz_create.render),
    Screen("my-quiz", "My quiz", my_quiz.render),
    Screen("solve", "Solve", quiz_solve.render, hidden=True),
    Screen("ranking", "Ranking", ranking.render, hidden=True),
]


def build_pages(factory: sessionmaker[Session], user: CurrentUser) -> list:
    pages = [
        st.Page(
            _bind(screen.render, factory, user),
            title=screen.title,
            url_path=screen.url_path,
            default=index == 0,
            visibility="hidden" if screen.hidden else "visible",
        )
        for index, screen in enumerate(SCREENS)
    ]
    st.session_state[_PAGES_KEY] = {screen.url_path: page for screen, page in zip(SCREENS, pages)}
    return pages


def open_quiz(quiz_id: int, url_path: str) -> None:
    # For example, the quiz list calls open_quiz(quiz.id, "solve")
    st.session_state[SELECTED_QUIZ_KEY] = quiz_id
    st.switch_page(st.session_state[_PAGES_KEY][url_path])


def selected_quiz_id() -> int | None:
    return st.session_state.get(SELECTED_QUIZ_KEY)


def _bind(render: Render, factory: sessionmaker[Session], user: CurrentUser) -> Callable[[], None]:
    def page() -> None:
        render(factory, user)

    return page