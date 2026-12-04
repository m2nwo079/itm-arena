import streamlit as st
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.domain.errors import AlreadyReportedError, HiddenQuizError, OwnQuizError
from itm_arena.services.moderation import report_quiz
from itm_arena.services.quiz_list import QuizListRow, list_quiz_rows
from itm_arena.ui.current_user import CurrentUser
from itm_arena.ui.selection import open_quiz

# The quiz whose Report button was pressed and is waiting for confirmation
CONFIRM_REPORT_KEY = "quiz_list_confirm_report"
# A message to show after the list is drawn again
NOTICE_KEY = "quiz_list_notice"


def render(factory: sessionmaker[Session], user: CurrentUser) -> None:
    st.header("Quizzes")
    notice = st.session_state.pop(NOTICE_KEY, None)
    if notice:
        reported, message = notice
        if reported:
            st.success(message)
        else:
            st.warning(message)
    rows = list_quiz_rows(factory, user.user_id)
    if not rows:
        st.info("No quizzes yet. Be the first to make one in Make my quiz.")
        return
    for row in rows:
        _render_row(factory, user, row)


def _render_row(factory: sessionmaker[Session], user: CurrentUser, row: QuizListRow) -> None:
    with st.container(border=True):
        st.markdown(f"**{row.title}**")
        captions = []
        if row.is_own:
            captions.append("Your quiz")
        if row.solved:
            captions.append("Solved")
        if row.reported:
            captions.append("Reported")
        if captions:
            st.caption(" · ".join(captions))

        solve_column, ranking_column, report_column = st.columns(3)
        # Solving is allowed once, and never on your own quiz
        if not row.is_own and not row.solved:
            if solve_column.button("Solve", key=f"quiz_list_solve_{row.quiz_id}"):
                open_quiz(row.quiz_id, "solve")
        if ranking_column.button("Ranking", key=f"quiz_list_ranking_{row.quiz_id}"):
            open_quiz(row.quiz_id, "ranking")
        # Reporting is allowed once per quiz, and never on your own quiz (#15)
        if not row.is_own and not row.reported:
            report_column.button(
                "Report",
                key=f"quiz_list_report_{row.quiz_id}",
                on_click=_ask_to_confirm,
                args=(row.quiz_id,),
            )

        if st.session_state.get(CONFIRM_REPORT_KEY) == row.quiz_id:
            _render_report_confirmation(factory, user, row)


def _render_report_confirmation(
    factory: sessionmaker[Session], user: CurrentUser, row: QuizListRow
) -> None:
    st.warning(
        "Report this quiz for breaking the privacy rules? "
        "A report cannot be undone, and a quiz is hidden after three reports."
    )
    confirm_column, cancel_column = st.columns(2)
    if confirm_column.button("Confirm report", key=f"quiz_list_confirm_{row.quiz_id}"):
        st.session_state.pop(CONFIRM_REPORT_KEY, None)
        st.session_state[NOTICE_KEY] = _report(factory, user, row.quiz_id)
        st.rerun()
    if cancel_column.button("Cancel", key=f"quiz_list_cancel_{row.quiz_id}"):
        st.session_state.pop(CONFIRM_REPORT_KEY, None)
        st.rerun()


def _ask_to_confirm(quiz_id: int) -> None:
    st.session_state[CONFIRM_REPORT_KEY] = quiz_id


def _report(
    factory: sessionmaker[Session], user: CurrentUser, quiz_id: int
) -> tuple[bool, str]:
    # Returns whether the report was saved, and the message to show
    try:
        report_quiz(factory, quiz_id, user.user_id)
    except AlreadyReportedError:
        return False, "You have already reported this quiz."
    except (HiddenQuizError, OwnQuizError):
        return False, "This quiz cannot be reported."
    return True, "Thank you. The quiz has been reported."
