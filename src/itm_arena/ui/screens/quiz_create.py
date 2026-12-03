import streamlit as st
from sqlalchemy.orm import Session, sessionmaker

from itm_arena.db.repository import QuizRepository
from itm_arena.db.session import session_scope
from itm_arena.domain.errors import QuizAlreadyExistsError
from itm_arena.domain.types import QuestionDraft, QuizDraft, ValidationError
from itm_arena.domain.validation import (
    CHOICE_COUNT,
    QUESTION_COUNT,
    normalize_quiz,
    validate_quiz,
)
from itm_arena.services.quizzes import create_quiz
from itm_arena.ui.current_user import CurrentUser

# Every key on this screen starts with "quiz_create_", so it cannot clash
# with widgets on other screens (the same rule as #36)
STAGE_KEY = "quiz_create_stage"
DRAFT_KEY = "quiz_create_draft"
ERRORS_KEY = "quiz_create_errors"
SAVED_KEY = "quiz_create_saved"

# Kept in line with the Privacy section of CODE_OF_CONDUCT (#17)
PRIVACY_NOTICE = (
    "Your quiz will be visible to other ITM students. "
    "Do not include another person's personal information without their consent. "
    "Do not include sensitive information about yourself, such as your phone number, "
    "student ID, address, or account details. "
    "Quizzes that break these rules can be reported and hidden."
)

# Shown instead of the validation message when it would confuse a user
FRIENDLY_MESSAGES = {
    "INVALID_ANSWER": "Choose the correct answer.",
}


def text_key(question: int) -> str:
    return f"quiz_create_q{question}_text"


def choice_key(question: int, choice: int) -> str:
    return f"quiz_create_q{question}_c{choice}"


def answer_key(question: int) -> str:
    return f"quiz_create_q{question}_answer"


def render(factory: sessionmaker[Session], user: CurrentUser) -> None:
    st.header("Make my quiz")

    if _has_quiz(factory, user):
        if st.session_state.pop(SAVED_KEY, False):
            st.success("Your quiz has been saved.")
        st.info("You already have a quiz. Each user can make one quiz.")
        return

    st.info(PRIVACY_NOTICE)

    if st.session_state.get(STAGE_KEY) == "review":
        _render_review(factory, user)
    else:
        _render_edit()


def _has_quiz(factory: sessionmaker[Session], user: CurrentUser) -> bool:
    with session_scope(factory) as session:
        return QuizRepository(session).get_by_owner(user.user_id) is not None


def _render_edit() -> None:
    st.write(
        f"Write {QUESTION_COUNT} questions about yourself. "
        f"Each question has {CHOICE_COUNT} choices and one correct answer."
    )

    for question in range(1, QUESTION_COUNT + 1):
        st.subheader(f"Question {question}")
        st.text_input("Question", key=text_key(question))
        for choice in range(1, CHOICE_COUNT + 1):
            st.text_input(f"Choice {choice}", key=choice_key(question, choice))
        st.radio(
            "Correct answer",
            options=list(range(CHOICE_COUNT)),
            format_func=lambda index: f"Choice {index + 1}",
            index=None,
            horizontal=True,
            key=answer_key(question),
        )

    errors: list[ValidationError] = st.session_state.get(ERRORS_KEY, [])
    for error in errors:
        st.error(_error_text(error))

    st.button("Review", key="quiz_create_review", on_click=_go_to_review)


def _render_review(factory: sessionmaker[Session], user: CurrentUser) -> None:
    draft: QuizDraft = st.session_state[DRAFT_KEY]
    st.write("Check your questions. The correct answer is marked.")

    for question_number, question in enumerate(draft.questions, start=1):
        st.subheader(f"Question {question_number}")
        st.write(question.text)
        for index, choice in enumerate(question.choices):
            marker = " (correct answer)" if index == question.answer_index else ""
            st.write(f"{index + 1}. {choice}{marker}")

    back, confirm = st.columns(2)
    back.button("Back to edit", key="quiz_create_back", on_click=_go_back_to_edit)
    if confirm.button("Confirm and save", key="quiz_create_confirm", type="primary"):
        try:
            create_quiz(factory, user.user_id, user.nickname, draft)
        except QuizAlreadyExistsError:
            st.error("You already have a quiz. Each user can make one quiz.")
            return
        _clear_screen_state()
        st.session_state[SAVED_KEY] = True
        st.rerun()


def _go_to_review() -> None:
    # Runs before the next rerun, while the widget values are still available
    raw = QuizDraft(
        questions=[
            QuestionDraft(
                text=st.session_state.get(text_key(question), ""),
                choices=[
                    st.session_state.get(choice_key(question, choice), "")
                    for choice in range(1, CHOICE_COUNT + 1)
                ],
                answer_index=_selected_answer(question),
            )
            for question in range(1, QUESTION_COUNT + 1)
        ]
    )
    # Clean first, then validate the cleaned draft and keep that same draft,
    # so the saved text is exactly the text that passed validation (#3)
    draft = normalize_quiz(raw)
    errors = validate_quiz(draft)
    if errors:
        st.session_state[ERRORS_KEY] = errors
        return
    st.session_state.pop(ERRORS_KEY, None)
    st.session_state[DRAFT_KEY] = draft
    st.session_state[STAGE_KEY] = "review"


def _go_back_to_edit() -> None:
    # The edit widgets are not drawn on the review step, so Streamlit forgets
    # their values; put the cleaned draft back before they are drawn again
    draft: QuizDraft = st.session_state[DRAFT_KEY]
    for question_number, question in enumerate(draft.questions, start=1):
        st.session_state[text_key(question_number)] = question.text
        for choice_number, choice in enumerate(question.choices, start=1):
            st.session_state[choice_key(question_number, choice_number)] = choice
        st.session_state[answer_key(question_number)] = question.answer_index
    st.session_state[STAGE_KEY] = "edit"


def _selected_answer(question: int) -> int:
    selected = st.session_state.get(answer_key(question))
    # No selection becomes -1, which validate_quiz reports as INVALID_ANSWER
    return -1 if selected is None else selected


def _error_text(error: ValidationError) -> str:
    message = FRIENDLY_MESSAGES.get(error.code, error.message)
    if error.position is None:
        return message
    return f"Question {error.position}: {message}"


def _clear_screen_state() -> None:
    for key in list(st.session_state.keys()):
        if str(key).startswith("quiz_create_"):
            del st.session_state[key]
