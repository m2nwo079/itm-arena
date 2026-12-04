import streamlit as st
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.domain.errors import ArenaError
from itm_arena.domain.types import AttemptResult, QuestionView, SubmittedAnswer
from itm_arena.services.quizzes import attempt_result, start_attempt, submit_attempt
from itm_arena.ui.current_user import CurrentUser
from itm_arena.ui.selection import open_quiz, selected_quiz_id


def render(factory: sessionmaker[Session], user: CurrentUser) -> None:
    st.header("Solve")
    quiz_id = selected_quiz_id()
    if quiz_id is None:
        st.info("Choose a quiz on the Quizzes page in the sidebar first.")
        return
    try:
        # A saved attempt comes first, so after submitting the same screen shows the result
        result = attempt_result(factory, quiz_id, user.user_id)
        if result is not None:
            _render_result(quiz_id, result)
            return
        questions = start_attempt(factory, quiz_id, user.user_id)
    except ArenaError as error:
        # Own quiz, hidden or missing quiz: show the service's message as it is
        st.warning(str(error))
        return
    _render_questions(factory, user, quiz_id, questions)


def _render_questions(
    factory: sessionmaker[Session], user: CurrentUser, quiz_id: int, questions: list[QuestionView]
) -> None:
    st.caption("Choose one answer for each question. You can submit only once.")
    selected: dict[int, int | None] = {}
    for question in questions:
        selected[question.question_id] = st.radio(
            f"{question.position}. {question.text}",
            options=list(range(len(question.choices))),
            format_func=lambda index, choices=question.choices: choices[index],
            index=None,
            key=f"solve_{quiz_id}_{question.question_id}",
        )

    left = sum(1 for choice in selected.values() if choice is None)
    if left:
        st.caption(f"Answer every question to submit ({left} left).")
    if st.button("Submit", key=f"solve_submit_{quiz_id}", type="primary", disabled=left > 0):
        answers = [
            SubmittedAnswer(question_id=question_id, selected_index=choice)
            for question_id, choice in selected.items()
        ]
        try:
            submit_attempt(factory, quiz_id, user.user_id, answers)
        except ArenaError as error:
            st.warning(str(error))
            return
        st.rerun()


def _render_result(quiz_id: int, result: AttemptResult) -> None:
    st.subheader(f"Your score: {result.score} / {len(result.questions)}")
    for question in result.questions:
        with st.container(border=True):
            st.markdown(f"**{question.position}. {question.text}**")
            verdict = "Correct" if question.is_correct else "Wrong"
            st.markdown(
                f"{verdict} · Your answer: {question.choices[question.selected_index]}"
                f" · Correct answer: {question.choices[question.correct_index]}"
            )
    if st.button("See ranking", key=f"solve_ranking_{quiz_id}"):
        open_quiz(quiz_id, "ranking")
