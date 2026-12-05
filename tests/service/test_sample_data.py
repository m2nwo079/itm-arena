"""Checks on the sample data itself, with no database (#54)."""

from itm_arena.domain.nickname import validate_nickname
from itm_arena.domain.pin import validate_pin
from itm_arena.domain.validation import QUESTION_COUNT, normalize_quiz, validate_quiz
from itm_arena.services.sample_data import (
    SAMPLE_ATTEMPTS,
    SAMPLE_PIN,
    SAMPLE_QUIZZES,
    SAMPLE_SOLVER,
)

OWNERS = [nickname for nickname, _ in SAMPLE_QUIZZES]


def test_every_sample_draft_passes_validation():
    # The seed script saves these through the same checks as the creation screen
    for nickname, draft in SAMPLE_QUIZZES:
        assert validate_quiz(normalize_quiz(draft)) == [], nickname


def test_every_sample_account_is_valid():
    for nickname in OWNERS + [SAMPLE_SOLVER]:
        assert validate_nickname(nickname) == [], nickname
    assert validate_pin(SAMPLE_PIN) == []


def test_the_sample_attempts_follow_the_quiz_rules():
    pairs = [(owner, solver) for owner, solver, _ in SAMPLE_ATTEMPTS]
    # One attempt per quiz and solver, as the UNIQUE constraint requires
    assert len(pairs) == len(set(pairs))
    for owner, solver, score in SAMPLE_ATTEMPTS:
        assert owner in OWNERS
        assert solver != owner
        assert solver in OWNERS + [SAMPLE_SOLVER]
        assert 0 <= score <= QUESTION_COUNT

