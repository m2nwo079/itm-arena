"""Checks on the sample data and on seeding it (#54)."""

import os
import subprocess
import sys
from pathlib import Path

from datetime import datetime, timezone

import pytest

from itm_arena.db.session import (
    create_session_factory,
    create_sqlite_engine,
    create_tables,
)
from itm_arena.domain.nickname import validate_nickname
from itm_arena.domain.pin import validate_pin
from itm_arena.domain.validation import QUESTION_COUNT, normalize_quiz, validate_quiz
from itm_arena.services.auth import EntryStatus, enter
from itm_arena.services.moderation import list_visible_quizzes, set_hidden_by_owner
from itm_arena.services.ranking import my_quiz, quiz_ranking
from itm_arena.services.sample_data import (
    SAMPLE_ATTEMPTS,
    SAMPLE_NICKNAMES,
    SAMPLE_PIN,
    SAMPLE_QUIZZES,
    SAMPLE_SOLVER,
    SeedReport,
    seed_sample_data,
)
from itm_arena.ui.resources import DATABASE_URL_ENV

OWNERS = [nickname for nickname, _ in SAMPLE_QUIZZES]
NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)

SCRIPT = Path(__file__).resolve().parents[2] / "seed.py"

@pytest.fixture
def factory():
    engine = create_sqlite_engine()
    create_tables(engine)
    return create_session_factory(engine)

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

def test_seeding_an_empty_database_creates_the_sample_data(factory):
    report = seed_sample_data(factory, NOW)

    assert report == SeedReport(users=4, quizzes=3, attempts=6)
    assert len(list_visible_quizzes(factory)) == 3


def test_the_first_quiz_has_a_tie_at_the_top(factory):
    seed_sample_data(factory, NOW)
    owner = enter(factory, OWNERS[0], SAMPLE_PIN, NOW)
    view = my_quiz(factory, owner.user_id)

    ranking = quiz_ranking(factory, view.quiz_id)

    # Two solvers on 7 share rank 1, so the next one is rank 3
    assert [entry.rank for entry in ranking] == [1, 1, 3]
    assert [entry.score for entry in ranking] == [7, 7, 5]


def test_every_sample_user_can_log_in_with_the_sample_pin(factory):
    seed_sample_data(factory, NOW)

    for nickname in SAMPLE_NICKNAMES:
        result = enter(factory, nickname, SAMPLE_PIN, NOW)
        assert result.status is EntryStatus.LOGGED_IN, nickname


def test_a_taken_nickname_with_another_pin_stops_the_seeding(factory):
    taken = SAMPLE_NICKNAMES[0]
    enter(factory, taken, "9999", NOW)

    with pytest.raises(RuntimeError, match=taken):
        seed_sample_data(factory, NOW)

    assert list_visible_quizzes(factory) == []

def test_running_it_twice_changes_nothing(factory):
    first = seed_sample_data(factory, NOW)

    second = seed_sample_data(factory, NOW)

    assert first == SeedReport(users=4, quizzes=3, attempts=6)
    assert second == SeedReport(users=0, quizzes=0, attempts=0)
    assert len(list_visible_quizzes(factory)) == 3
    owner = enter(factory, OWNERS[0], SAMPLE_PIN, NOW)
    view = my_quiz(factory, owner.user_id)
    assert [entry.score for entry in quiz_ranking(factory, view.quiz_id)] == [7, 7, 5]


def test_a_hidden_quiz_does_not_stop_a_second_run(factory):
    seed_sample_data(factory, NOW)
    owner = enter(factory, OWNERS[0], SAMPLE_PIN, NOW)
    view = my_quiz(factory, owner.user_id)
    set_hidden_by_owner(factory, view.quiz_id, owner.user_id, True)

    report = seed_sample_data(factory, NOW)

    assert report == SeedReport(users=0, quizzes=0, attempts=0)
    assert len(list_visible_quizzes(factory)) == 2

def test_the_script_fills_the_database_it_is_pointed_at(tmp_path):
    # Runs the real entry point twice, so this covers the override in
    # ui/resources.py and the "already there" path across two processes
    environment = dict(
        os.environ, **{DATABASE_URL_ENV: f"sqlite+pysqlite:///{tmp_path / 'demo.db'}"}
    )

    first = subprocess.run(
        [sys.executable, str(SCRIPT)], capture_output=True, text=True, env=environment
    )
    second = subprocess.run(
        [sys.executable, str(SCRIPT)], capture_output=True, text=True, env=environment
    )

    assert first.returncode == 0, first.stderr
    assert "Created 4 users, 3 quizzes and 6 attempts" in first.stdout
    assert second.returncode == 0, second.stderr
    assert "Sample data is already there." in second.stdout
    assert (tmp_path / "demo.db").exists()

