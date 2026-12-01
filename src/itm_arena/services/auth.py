from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from sqlalchemy.orm import Session, sessionmaker

from itm_arena.db.models import User
from itm_arena.db.repository import UserRepository
from itm_arena.db.session import session_scope
from itm_arena.domain.errors import AccountLockedError, InvalidPinError
from itm_arena.domain.nickname import (
    make_nickname_key,
    normalize_nickname,
    validate_nickname,
)
from itm_arena.domain.pin import (
    LoginState,
    ensure_not_locked,
    generate_salt,
    hash_pin,
    register_failure,
    register_success,
    validate_pin,
    verify_pin,
)
from itm_arena.domain.types import ValidationError


class EntryStatus(Enum):
    CREATED = "created"
    LOGGED_IN = "logged_in"
    INVALID_FORMAT = "invalid_format"
    WRONG_PIN = "wrong_pin"
    LOCKED = "locked"


@dataclass(frozen=True)
class EntryResult:
    status: EntryStatus
    user_id: int | None = None
    nickname: str | None = None
    errors: list[ValidationError] = field(default_factory=list)
    locked_until: datetime | None = None


def enter(
    factory: sessionmaker[Session], nickname: str, pin: str, now: datetime
) -> EntryResult:
    # Sign up a new nickname or log in an existing one.
    # Every outcome is returned instead of raised, so the session commits
    # and a failed attempt is never rolled back.
    errors = validate_nickname(nickname) + validate_pin(pin)
    if errors:
        return EntryResult(EntryStatus.INVALID_FORMAT, errors=errors)

    nickname_key = make_nickname_key(nickname)
    with session_scope(factory) as session:
        users = UserRepository(session)
        user = users.get_by_nickname_key(nickname_key)
        if user is None:
            salt = generate_salt()
            user = users.add(
                nickname=normalize_nickname(nickname),
                nickname_key=nickname_key,
                pin_hash=hash_pin(pin, salt),
                pin_salt=salt,
            )
            return EntryResult(EntryStatus.CREATED, user.id, user.nickname)

        state = LoginState(user.failed_attempts, user.locked_until)
        try:
            # The PIN is not checked at all while the account is locked
            ensure_not_locked(state, now)
        except AccountLockedError:
            return EntryResult(EntryStatus.LOCKED, locked_until=state.locked_until)
        # Any lock time left here has already expired, so drop it before saving
        state = LoginState(state.failed_attempts, None)

        try:
            verify_pin(pin, user.pin_salt, user.pin_hash)
        except InvalidPinError:
            new_state = register_failure(state, now)
            _save_login_state(user, new_state)
            # register_failure keeps an expired lock time, so compare with now
            if new_state.locked_until is not None:
                return EntryResult(
                    EntryStatus.LOCKED, locked_until=new_state.locked_until
                )
            return EntryResult(EntryStatus.WRONG_PIN)

        _save_login_state(user, register_success())
        return EntryResult(EntryStatus.LOGGED_IN, user.id, user.nickname)


def _save_login_state(user: User, state: LoginState) -> None:
    # The user row is attached to the session, so the commit stores these values
    user.failed_attempts = state.failed_attempts
    user.locked_until = state.locked_until