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


@dataclass(frozen=True)
class ValidationError:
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
class MyQuizView:
    # The owner's own quiz as the management screen shows it (#13)
    quiz_id: int
    title: str
    hidden_by_owner: bool
    # Hidden after three reports, which the owner cannot undo
    hidden_by_reports: bool
    report_count: int
    attempt_count: int
