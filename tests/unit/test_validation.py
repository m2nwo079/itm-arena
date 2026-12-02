import unicodedata

from itm_arena.db import models
from itm_arena.domain import validation
from itm_arena.domain.types import QuestionDraft, QuizDraft
from itm_arena.domain.validation import normalize_quiz, validate_quiz


def valid_question(n=1):
    return QuestionDraft(
        text=f"Question {n}?",
        choices=["Apple", "Banana", "Cherry", "Grape"],
        answer_index=0,
    )


def quiz_with(question, position=1):
    # A valid 10-question quiz where only one question is replaced
    questions = [valid_question(n) for n in range(1, 11)]
    questions[position - 1] = question
    return QuizDraft(questions=questions)


def codes(errors):
    return [(e.code, e.position) for e in errors]


def test_valid_quiz_returns_empty_list():
    quiz = QuizDraft(questions=[valid_question(n) for n in range(1, 11)])
    assert validate_quiz(quiz) == []


# QUESTION_COUNT


def test_nine_questions_returns_question_count():
    quiz = QuizDraft(questions=[valid_question(n) for n in range(1, 10)])
    assert codes(validate_quiz(quiz)) == [("QUESTION_COUNT", None)]


def test_eleven_questions_returns_question_count():
    quiz = QuizDraft(questions=[valid_question(n) for n in range(1, 12)])
    assert codes(validate_quiz(quiz)) == [("QUESTION_COUNT", None)]


def test_no_questions_returns_question_count():
    assert codes(validate_quiz(QuizDraft(questions=[]))) == [("QUESTION_COUNT", None)]


# EMPTY_QUESTION and QUESTION_TOO_LONG


def test_empty_question_returns_empty_question():
    question = QuestionDraft(text="", choices=["A", "B", "C", "D"], answer_index=0)
    assert codes(validate_quiz(quiz_with(question, 3))) == [("EMPTY_QUESTION", 3)]


def test_whitespace_only_question_counts_as_empty():
    question = QuestionDraft(text="   ", choices=["A", "B", "C", "D"], answer_index=0)
    assert codes(validate_quiz(quiz_with(question))) == [("EMPTY_QUESTION", 1)]


def test_question_of_100_characters_is_valid():
    question = QuestionDraft(text="a" * 100, choices=["A", "B", "C", "D"], answer_index=0)
    assert validate_quiz(quiz_with(question)) == []


def test_question_of_101_characters_returns_question_too_long():
    question = QuestionDraft(text="a" * 101, choices=["A", "B", "C", "D"], answer_index=0)
    assert codes(validate_quiz(quiz_with(question))) == [("QUESTION_TOO_LONG", 1)]


def test_surrounding_spaces_do_not_count_toward_length():
    question = QuestionDraft(
        text="  " + "a" * 100 + "  ", choices=["A", "B", "C", "D"], answer_index=0
    )
    assert validate_quiz(quiz_with(question)) == []


# EMPTY_CHOICE, CHOICE_TOO_LONG, DUPLICATE_CHOICE


def test_empty_choice_returns_empty_choice():
    question = QuestionDraft(text="Q?", choices=["A", "", "C", "D"], answer_index=0)
    assert codes(validate_quiz(quiz_with(question, 5))) == [("EMPTY_CHOICE", 5)]


def test_whitespace_only_choice_counts_as_empty():
    question = QuestionDraft(text="Q?", choices=["A", "  ", "C", "D"], answer_index=0)
    assert codes(validate_quiz(quiz_with(question))) == [("EMPTY_CHOICE", 1)]


def test_choice_of_50_characters_is_valid():
    question = QuestionDraft(text="Q?", choices=["a" * 50, "B", "C", "D"], answer_index=0)
    assert validate_quiz(quiz_with(question)) == []


def test_choice_of_51_characters_returns_choice_too_long():
    question = QuestionDraft(text="Q?", choices=["a" * 51, "B", "C", "D"], answer_index=0)
    assert codes(validate_quiz(quiz_with(question))) == [("CHOICE_TOO_LONG", 1)]


def test_duplicate_choice_returns_duplicate_choice():
    question = QuestionDraft(text="Q?", choices=["A", "A", "C", "D"], answer_index=0)
    assert codes(validate_quiz(quiz_with(question, 2))) == [("DUPLICATE_CHOICE", 2)]


def test_choices_differing_only_in_surrounding_spaces_are_duplicates():
    question = QuestionDraft(text="Q?", choices=["A", " A ", "C", "D"], answer_index=0)
    assert codes(validate_quiz(quiz_with(question))) == [("DUPLICATE_CHOICE", 1)]


def test_choices_differing_in_case_are_not_duplicates():
    question = QuestionDraft(text="Q?", choices=["Apple", "apple", "C", "D"], answer_index=0)
    assert validate_quiz(quiz_with(question)) == []


def test_duplicate_is_reported_once_per_question():
    question = QuestionDraft(text="Q?", choices=["A", "A", "A", "A"], answer_index=0)
    assert codes(validate_quiz(quiz_with(question))) == [("DUPLICATE_CHOICE", 1)]


def test_two_empty_choices_are_not_reported_as_duplicates():
    question = QuestionDraft(text="Q?", choices=["", "", "C", "D"], answer_index=0)
    assert codes(validate_quiz(quiz_with(question))) == [
        ("EMPTY_CHOICE", 1),
        ("EMPTY_CHOICE", 1),
    ]


# CHOICE_COUNT


def test_three_choices_returns_choice_count():
    # answer_index 3 is in range, so only the missing choice is reported
    question = QuestionDraft(text="Q?", choices=["A", "B", "C"], answer_index=3)
    assert codes(validate_quiz(quiz_with(question, 4))) == [("CHOICE_COUNT", 4)]


def test_five_choices_returns_choice_count():
    question = QuestionDraft(text="Q?", choices=["A", "B", "C", "D", "E"], answer_index=0)
    assert codes(validate_quiz(quiz_with(question))) == [("CHOICE_COUNT", 1)]


# INVALID_ANSWER


def test_answer_index_0_and_3_are_valid():
    for index in (0, 3):
        question = QuestionDraft(text="Q?", choices=["A", "B", "C", "D"], answer_index=index)
        assert validate_quiz(quiz_with(question)) == []


def test_answer_index_minus_1_returns_invalid_answer():
    question = QuestionDraft(text="Q?", choices=["A", "B", "C", "D"], answer_index=-1)
    assert codes(validate_quiz(quiz_with(question))) == [("INVALID_ANSWER", 1)]


def test_answer_index_4_returns_invalid_answer():
    question = QuestionDraft(text="Q?", choices=["A", "B", "C", "D"], answer_index=4)
    assert codes(validate_quiz(quiz_with(question))) == [("INVALID_ANSWER", 1)]


# All errors at once


def test_returns_all_errors_at_once():
    broken = QuestionDraft(text="", choices=["A", "A", "", "a" * 51], answer_index=7)
    questions = [valid_question(n) for n in range(1, 10)]
    questions[1] = broken
    quiz = QuizDraft(questions=questions)
    assert codes(validate_quiz(quiz)) == [
        ("QUESTION_COUNT", None),
        ("EMPTY_QUESTION", 2),
        ("DUPLICATE_CHOICE", 2),
        ("EMPTY_CHOICE", 2),
        ("CHOICE_TOO_LONG", 2),
        ("INVALID_ANSWER", 2),
    ]


# Unicode normalization


def test_decomposed_korean_choice_is_counted_after_nfc():
    # 17 syllables become 51 code points in NFD, but only 17 in NFC
    choice = unicodedata.normalize("NFD", "각" * 17)
    assert len(choice) == 51
    question = QuestionDraft(text="Q?", choices=[choice, "B", "C", "D"], answer_index=0)
    assert validate_quiz(quiz_with(question)) == []


def test_nfc_and_nfd_forms_are_duplicates():
    nfc = unicodedata.normalize("NFC", "민우")
    nfd = unicodedata.normalize("NFD", "민우")
    question = QuestionDraft(text="Q?", choices=[nfc, nfd, "C", "D"], answer_index=0)
    assert codes(validate_quiz(quiz_with(question))) == [("DUPLICATE_CHOICE", 1)]


# normalize_quiz


def test_normalize_quiz_trims_and_applies_nfc():
    nfd = unicodedata.normalize("NFD", "민우")
    raw = QuizDraft(
        questions=[
            QuestionDraft(text="  Q?  ", choices=[f" {nfd} ", "B ", " C", "D"], answer_index=2)
        ]
    )
    cleaned = normalize_quiz(raw).questions[0]
    assert cleaned.text == "Q?"
    assert cleaned.choices == [unicodedata.normalize("NFC", "민우"), "B", "C", "D"]
    assert cleaned.answer_index == 2


def test_normalized_text_stays_within_the_limit_that_was_checked():
    # 100 characters with spaces around passes, and is saved as 100 characters
    raw = quiz_with(
        QuestionDraft(text="  " + "a" * 100 + "  ", choices=["A", "B", "C", "D"], answer_index=0)
    )
    cleaned = normalize_quiz(raw)
    assert validate_quiz(cleaned) == []
    assert len(cleaned.questions[0].text) == 100


# Constants shared with the database layer


def test_limits_match_the_database_models():
    assert validation.QUESTION_COUNT == models.QUESTION_COUNT
    assert validation.CHOICE_COUNT == models.CHOICE_COUNT
    assert validation.MAX_QUESTION_LENGTH == models.QUESTION_TEXT_MAX_LENGTH
    assert validation.MAX_CHOICE_LENGTH == models.CHOICE_MAX_LENGTH
