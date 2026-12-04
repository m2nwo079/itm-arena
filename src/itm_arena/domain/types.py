from dataclasses import dataclass


@dataclass(frozen=True)
class QuestionDraft:
    text: str
    # Exactly four choices are expected
    choices: list[str]
    # Zero-based index of the correct choice (0 to 3)
    answer_index: int


@dataclass(frozen=True)
class QuizDraft:
    questions: list[QuestionDraft]


@dataclass(frozen=True)
class QuestionView:
    # Sent to the solver, so it never includes the answer
    question_id: int
    position: int
    text: str
    choices: list[str]


@dataclass(frozen=True)
class SubmittedAnswer:
    question_id: int
    # Zero-based index chosen by the solver
    selected_index: int


# Every code a ValidationError can carry, and the module that produces it.
# Add a new code here in the same pull request that starts using it.
#   QUESTION_COUNT, EMPTY_QUESTION, QUESTION_TOO_LONG, CHOICE_COUNT,
#   EMPTY_CHOICE, CHOICE_TOO_LONG, DUPLICATE_CHOICE, INVALID_ANSWER: validation.py (#3)
#   INVALID_PIN_FORMAT: pin.py (#5)
#   INVALID_NICKNAME_FORMAT: nickname.py (#31)
VALIDATION_ERROR_CODES = frozenset(
    {
        "QUESTION_COUNT",
        "EMPTY_QUESTION",
        "QUESTION_TOO_LONG",
        "CHOICE_COUNT",
        "EMPTY_CHOICE",
        "CHOICE_TOO_LONG",
        "DUPLICATE_CHOICE",
        "INVALID_ANSWER",
        "INVALID_PIN_FORMAT",
        "INVALID_NICKNAME_FORMAT",
    }
)


@dataclass(frozen=True)
class ValidationError:
    # One of VALIDATION_ERROR_CODES
    code: str
    # Question number from 1 to 10, or None for quiz-level errors
    position: int | None
    message: str



@dataclass(frozen=True)
class AnswerKey:
    # Correct answer for one saved question, passed from the DB layer to grading
    question_id: int
    # Zero-based index of the correct choice (0 to 3)
    answer_index: int


@dataclass(frozen=True)
class RankedEntry:
    # Standard competition rank: scores 10, 10, 8 get ranks 1, 1, 3
    rank: int
    nickname: str
    score: int
    
    
@dataclass(frozen=True)
class GradeResult:
    # Number of correct answers (0 to 10 for a full quiz)
    score: int
    # question_id -> True if the submitted answer was correct
    correct_by_question: dict[int, bool]


@dataclass(frozen=True)
class QuestionResult:
    # One question of a saved attempt, as the result screen shows it (#12)
    position: int
    text: str
    choices: list[str]
    # Zero-based indexes, like answer_index and selected_index
    selected_index: int
    correct_index: int
    is_correct: bool


@dataclass(frozen=True)
class AttemptResult:
    # A saved attempt with its correct answers, given out only after submitting (#12)
    score: int
    # In question order, positions 1 to 10
    questions: list[QuestionResult]


@dataclass(frozen=True)
class MyQuizView:
    # The owner's own quiz as the management screen shows it (#13)
    quiz_id: int
    title: str
    hidden_by_owner: bool
    # Hidden after three reports, which the owner cannot undo
    hidden_by_reports: bool
    report_count: int
    attempt_count: int
    