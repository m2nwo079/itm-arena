import unicodedata
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import func, select

from itm_arena.db.models import User
from itm_arena.db.session import (
    create_session_factory,
    create_sqlite_engine,
    create_tables,
)
from itm_arena.domain.pin import LOCK_DURATION, MAX_FAILED_ATTEMPTS, hash_pin
from itm_arena.services.auth import EntryStatus, enter

NOW = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)
PIN = "1234"
WRONG_PIN = "9999"


@pytest.fixture
def factory():
    engine = create_sqlite_engine()
    create_tables(engine)
    return create_session_factory(engine)


def read_user(factory, nickname_key):
    # Read in a new session so the test sees only what was committed
    with factory() as session:
        return session.scalar(select(User).where(User.nickname_key == nickname_key))


def count_users(factory):
    with factory() as session:
        return session.scalar(select(func.count()).select_from(User))


def fail_times(factory, times, now=NOW):
    results = [enter(factory, "Minwoo", WRONG_PIN, now) for _ in range(times)]
    return results[-1]


def test_invalid_format_returns_errors_without_writing(factory):
    result = enter(factory, "a", "12", NOW)

    assert result.status is EntryStatus.INVALID_FORMAT
    assert {error.code for error in result.errors} == {
        "INVALID_NICKNAME_FORMAT",
        "INVALID_PIN_FORMAT",
    }
    assert count_users(factory) == 0


def test_new_nickname_creates_user_with_hashed_pin(factory):
    result = enter(factory, "Minwoo", PIN, NOW)

    assert result.status is EntryStatus.CREATED
    assert result.nickname == "Minwoo"
    user = read_user(factory, "minwoo")
    assert user.id == result.user_id
    assert user.pin_hash != PIN
    assert user.pin_hash == hash_pin(PIN, user.pin_salt)
    assert user.failed_attempts == 0
    assert user.locked_until is None


def test_two_users_with_the_same_pin_get_different_hashes(factory):
    enter(factory, "Minwoo", PIN, NOW)
    enter(factory, "Byunghwa", PIN, NOW)

    first = read_user(factory, "minwoo")
    second = read_user(factory, "byunghwa")
    assert first.pin_salt != second.pin_salt
    assert first.pin_hash != second.pin_hash


def test_decomposed_korean_nickname_is_stored_composed(factory):
    decomposed = unicodedata.normalize("NFD", "민우")

    result = enter(factory, decomposed, PIN, NOW)

    assert result.status is EntryStatus.CREATED
    assert read_user(factory, "민우").nickname == "민우"


def test_existing_nickname_with_correct_pin_logs_in(factory):
    created = enter(factory, "Minwoo", PIN, NOW)

    result = enter(factory, "Minwoo", PIN, NOW)

    assert result.status is EntryStatus.LOGGED_IN
    assert result.user_id == created.user_id
    assert count_users(factory) == 1


def test_nickname_in_other_case_logs_in_to_the_same_account(factory):
    created = enter(factory, "Minwoo", PIN, NOW)

    result = enter(factory, "MINWOO", PIN, NOW)

    assert result.status is EntryStatus.LOGGED_IN
    assert result.user_id == created.user_id
    assert result.nickname == "Minwoo"


def test_wrong_pin_count_is_committed(factory):
    enter(factory, "Minwoo", PIN, NOW)

    result = enter(factory, "Minwoo", WRONG_PIN, NOW)

    assert result.status is EntryStatus.WRONG_PIN
    assert read_user(factory, "minwoo").failed_attempts == 1


def test_correct_pin_resets_the_failure_count(factory):
    enter(factory, "Minwoo", PIN, NOW)
    fail_times(factory, 2)

    result = enter(factory, "Minwoo", PIN, NOW)

    assert result.status is EntryStatus.LOGGED_IN
    assert read_user(factory, "minwoo").failed_attempts == 0


def test_fifth_wrong_pin_locks_and_lock_time_is_stored(factory):
    enter(factory, "Minwoo", PIN, NOW)
    fourth = fail_times(factory, MAX_FAILED_ATTEMPTS - 1)
    assert fourth.status is EntryStatus.WRONG_PIN

    result = enter(factory, "Minwoo", WRONG_PIN, NOW)

    assert result.status is EntryStatus.LOCKED
    assert result.locked_until == NOW + LOCK_DURATION
    user = read_user(factory, "minwoo")
    # SQLite drops the timezone; UtcDateTime from #27 must restore it
    assert user.locked_until == NOW + LOCK_DURATION
    assert user.locked_until.tzinfo is not None
    assert user.failed_attempts == 0


def test_correct_pin_during_lock_is_rejected(factory):
    enter(factory, "Minwoo", PIN, NOW)
    fail_times(factory, MAX_FAILED_ATTEMPTS)

    result = enter(factory, "Minwoo", PIN, NOW + timedelta(minutes=5))

    assert result.status is EntryStatus.LOCKED
    assert result.locked_until == NOW + LOCK_DURATION
    assert read_user(factory, "minwoo").locked_until == NOW + LOCK_DURATION


def test_login_after_lock_expires_is_accepted(factory):
    enter(factory, "Minwoo", PIN, NOW)
    fail_times(factory, MAX_FAILED_ATTEMPTS)

    result = enter(factory, "Minwoo", PIN, NOW + LOCK_DURATION)

    assert result.status is EntryStatus.LOGGED_IN
    user = read_user(factory, "minwoo")
    assert user.locked_until is None
    assert user.failed_attempts == 0


def test_wrong_pin_after_lock_expires_starts_a_new_count(factory):
    enter(factory, "Minwoo", PIN, NOW)
    fail_times(factory, MAX_FAILED_ATTEMPTS)

    result = enter(factory, "Minwoo", WRONG_PIN, NOW + LOCK_DURATION)

    assert result.status is EntryStatus.WRONG_PIN
    user = read_user(factory, "minwoo")
    assert user.failed_attempts == 1
    # An expired lock time must not stay in the row
    assert user.locked_until is None