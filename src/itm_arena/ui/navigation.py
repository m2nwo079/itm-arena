from collections.abc import Callable
from dataclasses import dataclass

import streamlit as st
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.ui.current_user import CurrentUser
from itm_arena.ui.screens import my_quiz, quiz_create, quiz_list, quiz_solve, ranking
from itm_arena.ui.selection import remember_pages

Render = Callable[[sessionmaker[Session], CurrentUser], None]


@dataclass(frozen=True)
class Screen:
    url_path: str
    title: str
    render: Render
    # Hidden screens need a selected quiz, so they are opened with selection.open_quiz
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
    remember_pages({screen.url_path: page for screen, page in zip(SCREENS, pages)})
    return pages


def _bind(render: Render, factory: sessionmaker[Session], user: CurrentUser) -> Callable[[], None]:
    def page() -> None:
        render(factory, user)

    return page