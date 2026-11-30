import pytest

from itm_arena.domain.errors import HiddenQuizError
from itm_arena.domain.visibility import (
    ensure_quiz_visible,
    is_quiz_visible,
    should_hide_by_reports,
)


@pytest.mark.parametrize(
    ("hidden_by_owner", "hidden_by_reports", "expected"),
    [
        (False, False, True),
        (True, False, False),
        (False, True, False),
        (True, True, False),
    ],
)
def test_visible_only_when_neither_flag_is_set(hidden_by_owner, hidden_by_reports, expected):
    assert is_quiz_visible(hidden_by_owner, hidden_by_reports) is expected


@pytest.mark.parametrize(
    ("hidden_by_owner", "hidden_by_reports"),
    [(True, False), (False, True), (True, True)],
)
def test_ensure_visible_rejects_hidden_quizzes(hidden_by_owner, hidden_by_reports):
    with pytest.raises(HiddenQuizError):
        ensure_quiz_visible(hidden_by_owner, hidden_by_reports)


def test_ensure_visible_accepts_a_visible_quiz():
    ensure_quiz_visible(False, False)


@pytest.mark.parametrize(("count", "expected"), [(0, False), (2, False), (3, True), (4, True)])
def test_hide_from_the_third_report(count, expected):
    assert should_hide_by_reports(count) is expected